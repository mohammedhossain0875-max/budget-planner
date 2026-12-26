"""Database tables."""

from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # Only the Argon2 hash is stored, never the password itself.
    password_hash: Mapped[str] = mapped_column(String(255))
    # Part of every login token. Raising it logs the user out everywhere.
    token_version: Mapped[int] = mapped_column(default=0, server_default="0")
    home_currency: Mapped[str] = mapped_column(String(3))  # e.g. SAR
    local_currency: Mapped[str] = mapped_column(String(3))  # e.g. CAD
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    accounts: Mapped[list["Account"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Account(Base):
    """Somewhere money lives: a Saudi bank account, a Canadian bank account, cash..."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    currency: Mapped[str] = mapped_column(String(3))
    opening_balance_minor: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    user: Mapped[User] = relationship(back_populates="accounts")
    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )
    recurring_items: Mapped[list["RecurringItem"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )


class Transaction(Base):
    """One line in an account's history.

    kind:
      "expense" / "income"           normal spending and income (counted in summaries)
      "transfer_out" / "transfer_in" one side of a Transfer between your own accounts
                                     (NOT counted as spending or income)
    """

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    # Set for both sides of a transfer AND its fee, so they're deleted together.
    transfer_id: Mapped[int | None] = mapped_column(
        ForeignKey("transfers.id", ondelete="CASCADE"), index=True, default=None
    )
    # Set if a recurring item added this row. Kept (as None) when that item is stopped.
    recurring_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurring_items.id", ondelete="SET NULL"), index=True, default=None
    )
    amount_minor: Mapped[int]  # always positive, in the account's currency
    currency: Mapped[str] = mapped_column(String(3))
    category: Mapped[str] = mapped_column(String(50))
    occurred_on: Mapped[date] = mapped_column(Date, index=True)
    note: Mapped[str | None] = mapped_column(String(255), default=None)

    # Converted using the exchange rate ON THE DAY of the transaction, and saved,
    # so your history doesn't change every time the rate moves.
    local_amount_minor: Mapped[int]
    home_amount_minor: Mapped[int]

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    account: Mapped[Account] = relationship(back_populates="transactions")
    transfer: Mapped["Transfer | None"] = relationship(back_populates="transactions")
    recurring_item: Mapped["RecurringItem | None"] = relationship(back_populates="transactions")


class Transfer(Base):
    """Moving your own money between two of your accounts, e.g. SAR at Al Rajhi -> CAD at RBC.

    It creates linked rows: a "transfer_out" in the sending account, a "transfer_in"
    in the receiving account, and (if there is one) a "fees" expense.
    """

    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(primary_key=True)
    from_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    to_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    amount_sent_minor: Mapped[int]  # in the sending account's currency
    amount_received_minor: Mapped[int]  # in the receiving account's currency
    fee_minor: Mapped[int] = mapped_column(default=0)  # in the sending account's currency
    # The market rate that day, saved so we can show how much the bank's rate cost you.
    market_rate: Mapped[str] = mapped_column(String(40))
    occurred_on: Mapped[date] = mapped_column(Date, index=True)
    note: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    from_account: Mapped[Account] = relationship(foreign_keys=[from_account_id])
    to_account: Mapped[Account] = relationship(foreign_keys=[to_account_id])
    transactions: Mapped[list[Transaction]] = relationship(
        back_populates="transfer", cascade="all, delete-orphan"
    )


class Budget(Base):
    """A monthly spending limit for one category, e.g. groceries: 400 CAD from 2026-11.

    A budget applies from its start_month until a newer row for the same category
    takes over. Changing a budget adds a row instead of editing the old one, so past
    months keep the limit they really had (decision 29).
    """

    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("user_id", "category", "start_month"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    category: Mapped[str] = mapped_column(String(50))
    start_month: Mapped[date] = mapped_column(Date)  # always the 1st of the month
    # In the user's local currency. None = the budget stops from this month on.
    amount_minor: Mapped[int | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class RecurringItem(Base):
    """Something that repeats, e.g. rent: 1200 CAD on the 1st of every month."""

    __tablename__ = "recurring_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))  # expense or income
    amount_minor: Mapped[int]  # in the account's currency
    category: Mapped[str] = mapped_column(String(50))
    frequency: Mapped[str] = mapped_column(String(10))  # weekly, monthly or yearly
    start_on: Mapped[date] = mapped_column(Date)  # every later date is counted from this one
    next_due: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    account: Mapped[Account] = relationship(back_populates="recurring_items")
    # Stopping an item keeps its past transactions (their recurring_id becomes None).
    transactions: Mapped[list[Transaction]] = relationship(back_populates="recurring_item")


class RateAlert(Base):
    """"Email me when 1 SAR reaches 0.39 CAD." Sent once, then switched off."""

    __tablename__ = "rate_alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    from_currency: Mapped[str] = mapped_column(String(3))
    to_currency: Mapped[str] = mapped_column(String(3))
    direction: Mapped[str] = mapped_column(String(5))  # above (rises to the target) or below (falls to it)
    target_rate: Mapped[str] = mapped_column(String(40))
    active: Mapped[bool] = mapped_column(default=True)
    triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    triggered_rate: Mapped[str | None] = mapped_column(String(40), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PasswordReset(Base):
    """One "Forgot password?" link. Deleted once used."""

    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # Only a hash, like passwords: someone who sees the database can't use the link.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExchangeRate(Base):
    """Cache of daily rates, stored as "units of currency per 1 USD".

    Every pair can be derived from this: CAD->SAR = (SAR per USD) / (CAD per USD).
    Over time this table also becomes our own rate history for charts.
    """

    __tablename__ = "exchange_rates"
    __table_args__ = (UniqueConstraint("currency", "rate_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    currency: Mapped[str] = mapped_column(String(3))
    rate_date: Mapped[date] = mapped_column(Date)
    # Stored as text so the exact decimal survives (SQLite has no true decimal type).
    units_per_usd: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(50))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
