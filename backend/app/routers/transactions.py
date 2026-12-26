from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.deps import MONTH_PATTERN, get_rate_service, month_range, not_found
from app.models import Account, Transaction, User
from app.money import convert_minor, from_minor, to_minor
from app.rates import RateService
from app.recurring import add_due_transactions
from app.routers.accounts import get_owned_account
from app.schemas import Category, TransactionCreate, TransactionOut

router = APIRouter(prefix="/transactions", tags=["transactions"], dependencies=[Depends(add_due_transactions)])


def transaction_out(t: Transaction, user: User) -> TransactionOut:
    return TransactionOut(
        id=t.id,
        account_id=t.account_id,
        kind=t.kind,
        amount=from_minor(t.amount_minor),
        currency=t.currency,
        category=t.category,
        occurred_on=t.occurred_on,
        note=t.note,
        amount_local=from_minor(t.local_amount_minor),
        amount_home=from_minor(t.home_amount_minor),
        local_currency=user.local_currency,
        home_currency=user.home_currency,
        transfer_id=t.transfer_id,
        transfer_account_id=_other_account(t),
        recurring_id=t.recurring_id,
    )


def _other_account(t: Transaction) -> int | None:
    if t.transfer is None:
        return None
    if t.kind == "transfer_in":
        return t.transfer.from_account_id
    return t.transfer.to_account_id  # transfer_out, or the transfer's fee


def get_owned_transaction(db: Session, user: User, transaction_id: int) -> Transaction:
    t = db.get(Transaction, transaction_id)
    if t is None or t.account.user_id != user.id:
        raise not_found("Transaction")
    return t


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    account = get_owned_account(db, user, payload.account_id)
    today = rates.today()
    occurred_on = payload.occurred_on or today
    if occurred_on > today:
        # Decision 6: only things that happened. Planned ones are recurring items.
        raise HTTPException(status_code=422, detail="Future dates aren't supported yet")

    amount_minor = to_minor(payload.amount)
    # Decision 3: convert with the rate ON THE DAY it happened, and save the result.
    local_rate = rates.rate(account.currency, user.local_currency, occurred_on)
    home_rate = rates.rate(account.currency, user.home_currency, occurred_on)

    t = Transaction(
        account_id=account.id,
        kind=payload.kind,
        amount_minor=amount_minor,
        currency=account.currency,
        category=payload.category,
        occurred_on=occurred_on,
        note=payload.note,
        local_amount_minor=convert_minor(amount_minor, local_rate),
        home_amount_minor=convert_minor(amount_minor, home_rate),
    )
    db.add(t)
    db.commit()
    return transaction_out(t, user)


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    account_id: int | None = None,
    month: str | None = Query(None, pattern=MONTH_PATTERN, description="e.g. 2026-11"),
    category: Category | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Transaction).join(Account).where(Account.user_id == user.id)
    if account_id is not None:
        query = query.where(Transaction.account_id == account_id)
    if month is not None:
        start, end = month_range(month)
        query = query.where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
    if category is not None:
        query = query.where(Transaction.category == category)
    query = query.order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
    return [transaction_out(t, user) for t in db.scalars(query)]


@router.get("/{transaction_id}", response_model=TransactionOut)
def get_transaction(
    transaction_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return transaction_out(get_owned_transaction(db, user, transaction_id), user)


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    t = get_owned_transaction(db, user, transaction_id)
    if t.transfer_id is not None:
        # Deleting one side would leave money appearing from nowhere.
        raise HTTPException(status_code=409, detail="This is part of a transfer. Delete the whole transfer instead.")
    db.delete(t)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
