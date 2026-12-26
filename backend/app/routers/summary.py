from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.deps import MONTH_PATTERN, get_rate_service, month_range
from app.models import Account, Transaction, User
from app.money import from_minor
from app.rates import RateService
from app.recurring import add_due_transactions
from app.schemas import CategoryTotal, MonthSummary

router = APIRouter(prefix="/summary", tags=["summary"], dependencies=[Depends(add_due_transactions)])


@router.get("", response_model=MonthSummary)
def month_summary(
    month: str | None = Query(None, pattern=MONTH_PATTERN, description="e.g. 2026-11 (default: this month)"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    month = month or rates.today().strftime("%Y-%m")
    start, end = month_range(month)

    rows = db.execute(
        select(
            Transaction.kind,
            Transaction.category,
            func.sum(Transaction.local_amount_minor),
            func.sum(Transaction.home_amount_minor),
        )
        .join(Account)
        .where(
            Account.user_id == user.id,
            # Transfers between your own accounts are not spending or income.
            Transaction.kind.in_(("expense", "income")),
            Transaction.occurred_on >= start,
            Transaction.occurred_on < end,
        )
        .group_by(Transaction.kind, Transaction.category)
    ).all()

    income_local = income_home = expense_local = expense_home = 0
    by_category = []
    for kind, category, local, home in rows:
        if kind == "income":
            income_local += local
            income_home += home
        else:
            expense_local += local
            expense_home += home
            by_category.append((category, local, home))
    by_category.sort(key=lambda row: row[1], reverse=True)  # biggest spending first

    return MonthSummary(
        month=month,
        local_currency=user.local_currency,
        home_currency=user.home_currency,
        income_local=from_minor(income_local),
        income_home=from_minor(income_home),
        expenses_local=from_minor(expense_local),
        expenses_home=from_minor(expense_home),
        net_local=from_minor(income_local - expense_local),
        net_home=from_minor(income_home - expense_home),
        expenses_by_category=[
            CategoryTotal(category=c, total_local=from_minor(l), total_home=from_minor(h))
            for c, l, h in by_category
        ],
    )
