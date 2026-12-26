from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.deps import get_rate_service, month_range
from app.forecast import MONTHS_AHEAD, Flow, Month, simulate
from app.models import Account, Transaction, User
from app.money import convert_minor, from_minor
from app.rates import RateService
from app.recurring import add_due_transactions, add_months, upcoming_dates, user_items
from app.routers.accounts import balance_minor
from app.routers.budgets import budgets_in_effect, spending_by_category
from app.schemas import ForecastMonth, ForecastOut, UnbudgetedSpending

router = APIRouter(prefix="/forecast", tags=["forecast"], dependencies=[Depends(add_due_transactions)])


@router.get("", response_model=ForecastOut)
def get_forecast(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    today = rates.today()

    # Nobody knows future exchange rates, so everything is converted at today's.
    def to_local(amount_minor: int, currency: str) -> int:
        return convert_minor(amount_minor, rates.rate(currency, user.local_currency, today))

    accounts = db.scalars(select(Account).where(Account.user_id == user.id)).all()
    balance = sum(to_local(balance_minor(db, a), a.currency) for a in accounts)

    months = []
    for i in range(MONTHS_AHEAD):
        name = add_months(today.replace(day=1), i).strftime("%Y-%m")
        start, end = month_range(name)
        budgets = {c: b.amount_minor for c, b in budgets_in_effect(db, user, start).items()}
        spent = spending_by_category(db, user, name) if i == 0 else {}
        months.append(Month(start, end, budgets, spent))

    items = user_items(db, user)
    flows = [
        Flow(due, item.kind, item.category, to_local(item.amount_minor, item.account.currency))
        for item in items
        for due in upcoming_dates(item, months[-1].end - timedelta(days=1))
    ]
    runs_out_on, results = simulate(today, balance, months, flows)

    # Spending the forecast can't see: no budget and no recurring item for the category.
    covered = set(months[0].budgets) | {item.category for item in items if item.kind == "expense"}
    recent = db.execute(
        select(Transaction.category, func.sum(Transaction.local_amount_minor))
        .join(Account)
        .where(
            Account.user_id == user.id,
            Transaction.kind == "expense",
            Transaction.occurred_on > today - timedelta(days=90),
            Transaction.category.not_in(covered),
        )
        .group_by(Transaction.category)
        .order_by(func.sum(Transaction.local_amount_minor).desc())
    )
    return ForecastOut(
        currency=user.local_currency,
        today=today,
        balance=from_minor(balance),
        runs_out_on=runs_out_on,
        months_checked=MONTHS_AHEAD,
        has_plan=bool(flows) or any(m.budgets for m in months),
        months=[
            ForecastMonth(
                month=r.start.strftime("%Y-%m"),
                income=from_minor(r.income),
                recurring=from_minor(r.recurring),
                everyday=from_minor(r.everyday),
                lowest_balance=from_minor(r.lowest_balance),
                end_balance=from_minor(r.end_balance),
            )
            for r in results
        ],
        not_counted=[UnbudgetedSpending(category=c, spent=from_minor(s)) for c, s in recent],
    )
