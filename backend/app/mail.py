"""Sending email through any normal (SMTP) email service.

If SMTP_HOST isn't set, emails are saved as text files in backend/outbox/ instead,
so everything can be tried without an email account.
"""

import re
import smtplib
from collections.abc import Callable
from datetime import datetime
from email.message import EmailMessage

from app.config import MAIL_FROM, OUTBOX_DIR, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER

# (to, subject, text) -> None. Raises OSError (or smtplib.SMTPException, a kind of OSError) on failure.
Mailer = Callable[[str, str, str], None]


def send_email(to: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["From"] = MAIL_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)

    if not SMTP_HOST:
        OUTBOX_DIR.mkdir(exist_ok=True)
        name = f"{datetime.now():%Y%m%d-%H%M%S-%f}-{re.sub(r'[^a-z0-9]+', '-', subject.lower())[:40]}.txt"
        (OUTBOX_DIR / name).write_text(f"To: {to}\nSubject: {subject}\n\n{text}", encoding="utf-8")
        return

    # Port 465 is encrypted from the start; others (usually 587) switch to encryption with STARTTLS.
    if SMTP_PORT == 465:
        connection = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15)
    else:
        connection = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15)
    with connection as smtp:
        if SMTP_PORT != 465:
            smtp.starttls()
        if SMTP_USER:
            smtp.login(SMTP_USER, SMTP_PASSWORD)
        smtp.send_message(message)
