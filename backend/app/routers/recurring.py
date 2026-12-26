"""Recurring expenses and income: added to your transactions automatically when due."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.deps import get_rate_service, not_found
from app.models import RecurringItem, User
from app.money import from_minor, to_minor
from app.rates import RateService
from app.recurring import add_due_transactions, add_months, user_items
from app.routers.accounts import get_owned_account
from app.schemas import RecurringCreate, RecurringOut

router = APIRouter(prefix="/recurring", tags=["recurring"])


def recurring_out(item: RecurringItem) -> RecurringOut:
    return RecurringOut(
        id=item.id,
        name=item.name,
        account_id=item.account_id,
        account_name=item.account.name,
        kind=item.kind,
        amount=from_minor(item.amount_minor),
        currency=item.account.currency,
        category=item.category,
        frequency=item.frequency,
        next_due=item.next_due,
    )


@router.post("", response_model=RecurringOut, status_code=status.HTTP_201_CREATED)
def create_recurring(
    payload: RecurringCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    account = get_owned_account(db, user, payload.account_id)
    today = rates.today()
    if payload.start_on < today:
        # Past payments may already be in the history, so adding them could count them twice.
        raise HTTPException(status_code=422, detail="Pick the next date it's due: today or later")
    if payload.start_on > add_months(today, 24):
        raise HTTPException(status_code=422, detail="Pick a date within the next 2 years")
    item = RecurringItem(
        account_id=account.id,
        name=payload.name,
        kind=payload.kind,
        amount_minor=to_minor(payload.amount),
        category=payload.category,
        frequency=payload.frequency,
        start_on=payload.start_on,
        next_due=payload.start_on,
    )
    db.add(item)
    db.commit()
    add_due_transactions(user, db, rates)  # in case it's due today
    return recurring_out(item)


@router.get("", response_model=list[RecurringOut], dependencies=[Depends(add_due_transactions)])
def list_recurring(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [recurring_out(item) for item in user_items(db, user)]


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def stop_recurring(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Stops future payments. Transactions it already added are kept."""
    item = db.get(RecurringItem, item_id)
    if item is None or item.account.user_id != user.id:
        raise not_found("Recurring item")
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
