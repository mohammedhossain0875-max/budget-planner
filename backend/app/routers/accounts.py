from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.deps import get_rate_service, not_found
from app.models import Account, Transaction, Transfer, User
from app.money import convert_minor, from_minor, to_minor
from app.rates import RateService, RateUnavailable
from app.recurring import add_due_transactions
from app.schemas import AccountCreate, AccountOut

router = APIRouter(prefix="/accounts", tags=["accounts"], dependencies=[Depends(add_due_transactions)])


def get_owned_account(db: Session, user: User, account_id: int) -> Account:
    account = db.get(Account, account_id)
    if account is None or account.user_id != user.id:
        raise not_found("Account")
    return account


def balance_minor(db: Session, account: Account) -> int:
    """Opening balance + money in - money out, in the account's own currency."""
    money_in = Transaction.kind.in_(("income", "transfer_in"))
    signed = case((money_in, Transaction.amount_minor), else_=-Transaction.amount_minor)
    total = db.scalar(
        select(func.coalesce(func.sum(signed), 0)).where(Transaction.account_id == account.id)
    )
    return account.opening_balance_minor + int(total)


def account_out(db: Session, rates: RateService, user: User, account: Account) -> AccountOut:
    balance = balance_minor(db, account)

    def converted(currency: str):
        try:
            rate = rates.rate(account.currency, currency, rates.today())
        except RateUnavailable:
            return None  # still show the account, just without the conversion
        return from_minor(convert_minor(balance, rate))

    return AccountOut(
        id=account.id,
        name=account.name,
        currency=account.currency,
        opening_balance=from_minor(account.opening_balance_minor),
        balance=from_minor(balance),
        balance_local=converted(user.local_currency),
        balance_home=converted(user.home_currency),
        local_currency=user.local_currency,
        home_currency=user.home_currency,
    )


@router.post("", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def create_account(
    payload: AccountCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    account = Account(
        user_id=user.id,
        name=payload.name,
        currency=payload.currency,
        opening_balance_minor=to_minor(payload.opening_balance),
    )
    db.add(account)
    db.commit()
    return account_out(db, rates, user, account)


@router.get("", response_model=list[AccountOut])
def list_accounts(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    accounts = db.scalars(select(Account).where(Account.user_id == user.id).order_by(Account.id))
    return [account_out(db, rates, user, a) for a in accounts]


@router.get("/{account_id}", response_model=AccountOut)
def get_account(
    account_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    return account_out(db, rates, user, get_owned_account(db, user, account_id))


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    account_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes the account, all its transactions and recurring items, and every transfer it was part of
    (including the other side of those transfers, so no half-transfers are left behind)."""
    account = get_owned_account(db, user, account_id)
    transfers = db.scalars(
        select(Transfer).where(or_(Transfer.from_account_id == account.id, Transfer.to_account_id == account.id))
    ).all()
    for transfer in transfers:
        db.delete(transfer)
    db.flush()  # remove the transfers (and their rows) first
    db.expire(account, ["transactions"])  # forget the account's already-deleted rows
    db.delete(account)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
