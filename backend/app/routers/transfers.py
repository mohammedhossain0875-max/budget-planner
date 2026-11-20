"""Transfers: moving your own money between two of your accounts.

Design (decisions 24-26):
- One Transfer record + linked rows in each account's history
  ("transfer_out" in the sender, "transfer_in" in the receiver), so balances
  and histories just work, while summaries ignore them: it's not spending.
- You enter what was sent AND what actually arrived; the market rate that day
  is saved too, so we can show how much the bank's exchange rate cost you.
- An optional fee is a real "fees" expense, because that money is gone.
"""

from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.deps import MONTH_PATTERN, get_rate_service, month_range, not_found
from app.models import Account, Transaction, Transfer, User
from app.money import convert_minor, from_minor, to_minor
from app.rates import RateService
from app.routers.accounts import get_owned_account
from app.schemas import TransferCreate, TransferOut

router = APIRouter(prefix="/transfers", tags=["transfers"])


def transfer_out(t: Transfer) -> TransferOut:
    market_rate = Decimal(t.market_rate)
    market_minor = convert_minor(t.amount_sent_minor, market_rate)
    rate_cost_minor = market_minor - t.amount_received_minor
    percent = (
        (Decimal(rate_cost_minor) * 100 / market_minor).quantize(Decimal("0.01"), ROUND_HALF_UP)
        if market_minor
        else Decimal("0.00")
    )
    return TransferOut(
        id=t.id,
        from_account_id=t.from_account_id,
        from_account_name=t.from_account.name,
        to_account_id=t.to_account_id,
        to_account_name=t.to_account.name,
        amount_sent=from_minor(t.amount_sent_minor),
        currency_sent=t.from_account.currency,
        amount_received=from_minor(t.amount_received_minor),
        currency_received=t.to_account.currency,
        fee=from_minor(t.fee_minor),
        occurred_on=t.occurred_on,
        note=t.note,
        market_rate=market_rate.quantize(Decimal("0.000001"), ROUND_HALF_UP),
        effective_rate=(Decimal(t.amount_received_minor) / t.amount_sent_minor).quantize(
            Decimal("0.000001"), ROUND_HALF_UP
        ),
        market_amount=from_minor(market_minor),
        rate_cost=from_minor(rate_cost_minor),
        rate_cost_percent=percent,
    )


def get_owned_transfer(db: Session, user: User, transfer_id: int) -> Transfer:
    t = db.get(Transfer, transfer_id)
    if t is None or t.from_account.user_id != user.id:
        raise not_found("Transfer")
    return t


@router.post("", response_model=TransferOut, status_code=status.HTTP_201_CREATED)
def create_transfer(
    payload: TransferCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    source = get_owned_account(db, user, payload.from_account_id)
    target = get_owned_account(db, user, payload.to_account_id)
    today = rates.today()
    occurred_on = payload.occurred_on or today
    if occurred_on > today:
        raise HTTPException(status_code=422, detail="Future dates aren't supported yet")

    market_rate = rates.rate(source.currency, target.currency, occurred_on)
    sent = to_minor(payload.amount_sent)
    received = (
        to_minor(payload.amount_received)
        if payload.amount_received is not None
        else convert_minor(sent, market_rate)
    )
    fee = to_minor(payload.fee)

    def history_row(account: Account, kind: str, amount_minor: int, category: str, note: str | None):
        # Converted at that day's rate, like every other transaction (decision 3).
        return Transaction(
            account_id=account.id,
            kind=kind,
            amount_minor=amount_minor,
            currency=account.currency,
            category=category,
            occurred_on=occurred_on,
            note=note,
            local_amount_minor=convert_minor(
                amount_minor, rates.rate(account.currency, user.local_currency, occurred_on)
            ),
            home_amount_minor=convert_minor(
                amount_minor, rates.rate(account.currency, user.home_currency, occurred_on)
            ),
        )

    transfer = Transfer(
        from_account_id=source.id,
        to_account_id=target.id,
        amount_sent_minor=sent,
        amount_received_minor=received,
        fee_minor=fee,
        market_rate=str(market_rate),
        occurred_on=occurred_on,
        note=payload.note,
    )
    transfer.transactions = [
        history_row(source, "transfer_out", sent, "transfer", payload.note),
        history_row(target, "transfer_in", received, "transfer", payload.note),
    ]
    if fee:
        transfer.transactions.append(
            history_row(source, "expense", fee, "fees", f"Fee for transfer to {target.name}")
        )
    db.add(transfer)
    db.commit()
    db.refresh(transfer)
    return transfer_out(transfer)


@router.get("", response_model=list[TransferOut])
def list_transfers(
    month: str | None = Query(None, pattern=MONTH_PATTERN, description="e.g. 2026-11"),
    account_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        select(Transfer)
        .join(Account, Transfer.from_account_id == Account.id)
        .where(Account.user_id == user.id)
    )
    if month is not None:
        start, end = month_range(month)
        query = query.where(Transfer.occurred_on >= start, Transfer.occurred_on < end)
    if account_id is not None:
        query = query.where(
            or_(Transfer.from_account_id == account_id, Transfer.to_account_id == account_id)
        )
    query = query.order_by(Transfer.occurred_on.desc(), Transfer.id.desc())
    return [transfer_out(t) for t in db.scalars(query)]


@router.get("/{transfer_id}", response_model=TransferOut)
def get_transfer(
    transfer_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return transfer_out(get_owned_transfer(db, user, transfer_id))


@router.delete("/{transfer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transfer(
    transfer_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes the transfer, both of its history rows, and its fee."""
    db.delete(get_owned_transfer(db, user, transfer_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
