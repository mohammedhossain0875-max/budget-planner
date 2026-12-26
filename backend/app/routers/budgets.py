"""Monthly budgets per category.

A budget applies from its start month until it's changed or stopped, so changing
one never rewrites the past (decision 29). Amounts are in the user's local currency
and compared with the local amount saved on each expense (decision 30).
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import BUDGET_WARNING_PERCENT
from app.database import get_db
from app.deps import get_rate_service, month_range, not_found
from app.models import Account, Budget, Transaction, User
from app.money import from_minor, to_minor
from app.rates import RateService
from app.recurring import add_due_transactions
from app.schemas import BudgetSet, BudgetStatus, Category, Month, MonthBudgets, UnbudgetedSpending

router = APIRouter(prefix="/budgets", tags=["budgets"], dependencies=[Depends(add_due_transactions)])


def budgets_in_effect(db: Session, user: User, month_start: date) -> dict[str, Budget]:
    """For each category, the newest budget that started in or before this month."""
    newest = (
        select(Budget.category, func.max(Budget.start_month).label("start_month"))
        .where(Budget.user_id == user.id, Budget.start_month <= month_start)
        .group_by(Budget.category)
        .subquery()
    )
    rows = db.scalars(
        select(Budget)
        .join(
            newest,
            (Budget.category == newest.c.category) & (Budget.start_month == newest.c.start_month),
        )
        .where(Budget.user_id == user.id, Budget.amount_minor.is_not(None))  # None = stopped
    )
    return {budget.category: budget for budget in rows}


def spending_by_category(db: Session, user: User, month: str) -> dict[str, int]:
    start, end = month_range(month)
    rows = db.execute(
        select(Transaction.category, func.sum(Transaction.local_amount_minor))
        .join(Account)
        .where(
            Account.user_id == user.id,
            Transaction.kind == "expense",
            Transaction.occurred_on >= start,
            Transaction.occurred_on < end,
        )
        .group_by(Transaction.category)
    )
    return {category: total for category, total in rows}


def budget_status(budget: Budget, spent: int) -> BudgetStatus:
    limit = budget.amount_minor
    # Compare whole cents, not the rounded percentage: 1 cent over is over.
    if spent > limit:
        state = "over"
    elif spent * 100 >= limit * BUDGET_WARNING_PERCENT:
        state = "near"
    else:
        state = "ok"
    return BudgetStatus(
        category=budget.category,
        amount=from_minor(limit),
        start_month=budget.start_month.strftime("%Y-%m"),
        spent=from_minor(spent),
        remaining=from_minor(limit - spent),
        percent_used=spent * 100 // limit,
        status=state,
    )


def month_budgets(db: Session, user: User, month: str) -> MonthBudgets:
    start, _ = month_range(month)
    budgets = budgets_in_effect(db, user, start)
    spending = spending_by_category(db, user, month)

    statuses = [budget_status(b, spending.get(category, 0)) for category, b in budgets.items()]
    statuses.sort(key=lambda s: (-s.percent_used, s.category))  # closest to the limit first
    unbudgeted = sorted(
        ((category, spent) for category, spent in spending.items() if category not in budgets),
        key=lambda row: row[1],
        reverse=True,
    )
    return MonthBudgets(
        month=month,
        currency=user.local_currency,
        total_budget=from_minor(sum(b.amount_minor for b in budgets.values())),
        total_spent=from_minor(sum(spending.get(category, 0) for category in budgets)),
        budgets=statuses,
        unbudgeted=[UnbudgetedSpending(category=c, spent=from_minor(s)) for c, s in unbudgeted],
    )


@router.get("", response_model=MonthBudgets)
def get_budgets(
    month: Annotated[Month | None, Query(description="e.g. 2026-11 (default: this month)")] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    return month_budgets(db, user, month or rates.today().strftime("%Y-%m"))


@router.put("/{category}", response_model=MonthBudgets)
def set_budget(
    category: Category,
    payload: BudgetSet,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    """Set a category's budget from a month on. Earlier months keep their old amount."""
    month = payload.start_month or rates.today().strftime("%Y-%m")
    start, _ = month_range(month)
    _set_from(db, user, category, start, to_minor(payload.amount))
    db.commit()
    return month_budgets(db, user, month)


@router.delete("/{category}", status_code=status.HTTP_204_NO_CONTENT)
def stop_budget(
    category: Category,
    from_month: Annotated[Month | None, Query(description="First month without the budget (default: this month)")] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    """Stop a budget from a month on. Earlier months keep it."""
    start, _ = month_range(from_month or rates.today().strftime("%Y-%m"))
    if category not in budgets_in_effect(db, user, start):
        raise not_found("Budget")

    # Remove what starts in or after that month, including changes planned for later.
    db.execute(
        delete(Budget).where(
            Budget.user_id == user.id, Budget.category == category, Budget.start_month >= start
        )
    )
    # If an older budget would now carry on into this month, mark where it ends.
    if category in budgets_in_effect(db, user, start):
        _set_from(db, user, category, start, None)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _set_from(db: Session, user: User, category: str, start: date, amount_minor: int | None) -> None:
    budget = db.scalar(
        select(Budget).where(
            Budget.user_id == user.id, Budget.category == category, Budget.start_month == start
        )
    )
    if budget is None:
        budget = Budget(user_id=user.id, category=category, start_month=start)
        db.add(budget)
    budget.amount_minor = amount_minor
