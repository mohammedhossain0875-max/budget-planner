"""Checks every active rate alert and emails the ones that reached their target.

Run once a day, after new rates are published (about 16:00 Central European Time):
    python -m app.check_alerts
It works while the website is closed. Running it more often is harmless.
"""

import logging
import sys
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import APP_URL
from app.database import SessionLocal
from app.mail import Mailer, send_email
from app.models import RateAlert, User, _now
from app.rates import RateService, RateUnavailable

log = logging.getLogger(__name__)


def target_reached(alert: RateAlert, rate: Decimal) -> bool:
    target = Decimal(alert.target_rate)
    return rate >= target if alert.direction == "above" else rate <= target


def alert_email(alert: RateAlert, rate: Decimal) -> tuple[str, str]:
    pair = f"1 {alert.from_currency} = {rate:.4f} {alert.to_currency}"
    moved = "risen to" if alert.direction == "above" else "fallen to"
    return (
        f"Rate alert: {pair}",
        f"The rate has {moved} your target.\n\n"
        f"Now:         {pair}\n"
        f"Your target: {alert.target_rate}\n\n"
        "This is the market rate. Your bank or transfer service may give you less.\n"
        "This alert is now off. You can turn it back on here:\n"
        f"{APP_URL}/rates\n",
    )


def check_alerts(db: Session, rates: RateService, send: Mailer) -> tuple[int, int]:
    """Returns (emails sent, problems)."""
    sent = problems = 0
    known: dict[tuple[str, str], Decimal | None] = {}  # look each currency pair up once
    rows = db.execute(
        select(RateAlert, User.email).join(User, RateAlert.user_id == User.id).where(RateAlert.active)
    ).all()
    for alert, email in rows:
        pair = (alert.from_currency, alert.to_currency)
        if pair not in known:
            try:
                known[pair] = rates.rate(*pair, rates.today())
            except RateUnavailable:
                log.warning("No rate for %s to %s", *pair)
                known[pair] = None
                problems += 1
        rate = known[pair]
        if rate is None or not target_reached(alert, rate):
            continue

        # Switch it off first, so two runs at the same time can't both send it.
        claimed = db.execute(
            update(RateAlert)
            .where(RateAlert.id == alert.id, RateAlert.active)
            .values(active=False, triggered_at=_now(), triggered_rate=f"{rate:.6f}")
        )
        db.commit()
        if not claimed.rowcount:
            continue
        try:
            send(email, *alert_email(alert, rate))
            sent += 1
        except OSError:
            log.exception("Could not send alert %s", alert.id)
            problems += 1
            db.execute(
                update(RateAlert)
                .where(RateAlert.id == alert.id)
                .values(active=True, triggered_at=None, triggered_rate=None)
            )
            db.commit()  # it's tried again next time
    return sent, problems


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    with SessionLocal() as session:
        sent_count, problem_count = check_alerts(session, RateService(session), send_email)
    print(f"Alert emails sent: {sent_count}, problems: {problem_count}")
    sys.exit(1 if problem_count else 0)  # so a scheduler notices failures
