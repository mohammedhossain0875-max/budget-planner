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


class Transaction(Base):
    """Money in (income) or out (expense) of one account."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # "expense" or "income"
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
