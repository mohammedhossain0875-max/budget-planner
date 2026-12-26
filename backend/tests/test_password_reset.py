import re
from datetime import datetime, timedelta, timezone

import pytest

from app import mail
from app.models import PasswordReset
from tests.conftest import signup

EMAIL = "faris@example.com"


def forgot(client, email=EMAIL):
    return client.post("/auth/forgot-password", json={"email": email})


def reset(client, token, password="brand-new-pass"):
    return client.post("/auth/reset-password", json={"token": token, "password": password})


def login(client, password):
    return client.post("/auth/login", data={"username": EMAIL, "password": password}).status_code


def token_in(email):
    return re.search(r"/reset-password#token=(\S+)", email[2]).group(1)


def change_reset(session_factory, **values):
    with session_factory() as db:
        for name, value in values.items():
            setattr(db.query(PasswordReset).one(), name, value)
        db.commit()


def test_reset_changes_the_password(client, emails):
    signup(client, password="old-password")
    assert forgot(client, "Faris@Example.com").status_code == 202
    assert emails[0][0] == EMAIL
    assert reset(client, token_in(emails[0])).status_code == 204
    assert login(client, "old-password") == 401
    assert login(client, "brand-new-pass") == 200


def test_link_works_only_once(client, emails):
    signup(client)
    forgot(client)
    token = token_in(emails[0])
    assert reset(client, token).status_code == 204
    assert reset(client, token, "attacker-pass").status_code == 400
    assert login(client, "brand-new-pass") == 200


def test_link_expires(client, emails, session_factory):
    signup(client, password="old-password")
    forgot(client)
    change_reset(session_factory, expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    assert reset(client, token_in(emails[0])).status_code == 400
    assert login(client, "old-password") == 200


def test_reset_logs_out_everywhere(client, emails):
    headers = signup(client)
    forgot(client)
    assert client.get("/auth/me", headers=headers).status_code == 200  # asking alone changes nothing
    reset(client, token_in(emails[0]))
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_unknown_email_gets_the_same_answer(client, emails):
    signup(client)
    known, unknown = forgot(client), forgot(client, "ghost@example.com")
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert [e[0] for e in emails] == [EMAIL]


def test_cooldown_and_only_newest_link_works(client, emails, session_factory):
    signup(client)
    forgot(client)
    assert forgot(client).status_code == 202
    assert len(emails) == 1  # too soon for another

    change_reset(session_factory, created_at=datetime.now(timezone.utc) - timedelta(minutes=3))
    forgot(client)
    assert len(emails) == 2
    assert reset(client, token_in(emails[0])).status_code == 400
    assert reset(client, token_in(emails[1])).status_code == 204


def test_token_is_not_stored(client, emails, session_factory):
    signup(client)
    forgot(client)
    with session_factory() as db:
        assert token_in(emails[0]) not in db.query(PasswordReset).one().token_hash


def test_bad_input(client, emails):
    signup(client)
    forgot(client)
    token = token_in(emails[0])
    assert reset(client, token, "short").status_code == 422
    assert reset(client, "made-up").status_code == 400
    assert reset(client, token).status_code == 204  # the failed tries didn't use it up


def test_without_smtp_emails_are_saved_to_the_outbox(tmp_path, monkeypatch):
    monkeypatch.setattr(mail, "SMTP_HOST", "")
    monkeypatch.setattr(mail, "OUTBOX_DIR", tmp_path / "outbox")
    mail.send_email("a@example.com", "Hello / there", "Text")
    (saved,) = (tmp_path / "outbox").iterdir()
    assert saved.read_text(encoding="utf-8") == "To: a@example.com\nSubject: Hello / there\n\nText"


@pytest.mark.parametrize("port", [465, 587])
def test_smtp_is_always_encrypted(monkeypatch, port):
    steps = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            steps.append(type(self).__name__)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def starttls(self):
            steps.append("starttls")

        def login(self, user, password):
            steps.append("login")

        def send_message(self, message):
            steps.append(message["To"])

    class FakeSSL(FakeSMTP):
        pass

    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", FakeSSL)
    monkeypatch.setattr(mail, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(mail, "SMTP_USER", "me")
    monkeypatch.setattr(mail, "SMTP_PORT", port)
    mail.send_email("a@example.com", "Hi", "Text")
    encrypted = ["FakeSSL"] if port == 465 else ["FakeSMTP", "starttls"]
    assert steps == [*encrypted, "login", "a@example.com"]
