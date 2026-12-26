"""Recurring items (rent, phone, money from home...) that add themselves when due.

There is no background job: due items are added whenever you use the app
(see add_due_transactions). If you were away for a while, every missed date is
added with the exchange rate of that date, like any other transaction.
"""

import calendar
from collections.abc import Iterator
from datetime import date, timedelta

from fastapi import Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.deps import get_rate_service
from app.models import Account, RecurringItem, Transaction, User
from app.money import convert_minor
from app.rates import RateService, RateUnavailable


def add_months(start: date, months: int) -> date:
    """Jan 31 + 1 month = Feb 28 (or 29): the last day if the month is too short."""
    years, month_index = divmod(start.month - 1 + months, 12)
    year, month = start.year + years, month_index + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def next_date(start_on: date, frequency: str, current: date) -> date:
    """The due date after `current`.

    Counted from start_on, not from `current`, so a payment on the 31st goes
    Jan 31 -> Feb 28 -> Mar 31 instead of getting stuck on the 28th.
    """
    if frequency == "weekly":
        return current + timedelta(days=7)
    if frequency == "yearly":
        return add_months(start_on, 12 * (current.year - start_on.year + 1))
    months = (current.year - start_on.year) * 12 + current.month - start_on.month
    return add_months(start_on, months + 1)


def upcoming_dates(item: RecurringItem, until: date) -> Iterator[date]:
    due = item.next_due
    while due <= until:
        yield due
        due = next_date(item.start_on, item.frequency, due)


def user_items(db: Session, user: User) -> list[RecurringItem]:
    return list(
        db.scalars(
            select(RecurringItem)
            .join(Account)
            .where(Account.user_id == user.id)
            .order_by(RecurringItem.next_due, RecurringItem.id)
        )
    )


def add_due_transactions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
) -> None:
    """Runs before every money-related request, so the data is always up to date."""
    today = rates.today()
    due_items = db.scalars(
        select(RecurringItem).join(Account).where(Account.user_id == user.id, RecurringItem.next_due <= today)
    ).all()
    for item in due_items:
        while item.next_due <= today:
            if not _add_one(db, rates, user, item):
                break


def _add_one(db: Session, rates: RateService, user: User, item: RecurringItem) -> bool:
    due, account = item.next_due, item.account
    try:
        local_rate = rates.rate(account.currency, user.local_currency, due)
        home_rate = rates.rate(account.currency, user.home_currency, due)
    except RateUnavailable:
        return False  # try again on a later request instead of breaking the page

    # The page loads several things at once. Only the request that manages to move
    # next_due forward adds the transaction, so nothing is ever added twice.
    claimed = db.execute(
        update(RecurringItem)
        .where(RecurringItem.id == item.id, RecurringItem.next_due == due)
        .values(next_due=next_date(item.start_on, item.frequency, due)),
        execution_options={"synchronize_session": False},
    )
    if claimed.rowcount:
        db.add(
            Transaction(
                account_id=account.id,
                recurring_id=item.id,
                kind=item.kind,
                amount_minor=item.amount_minor,
                currency=account.currency,
                category=item.category,
                occurred_on=due,
                note=item.name,
                local_amount_minor=convert_minor(item.amount_minor, local_rate),
                home_amount_minor=convert_minor(item.amount_minor, home_rate),
            )
        )
    db.commit()
    db.expire(item, ["next_due"])
    return bool(claimed.rowcount)
