"""Request and response shapes. Pydantic checks every request against these
automatically and returns a clear 422 error if something is wrong."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, EmailStr, Field, StringConstraints, model_validator

from app.config import (
    CATEGORIES,
    DEFAULT_HOME_CURRENCY,
    DEFAULT_LOCAL_CURRENCY,
    MONTH_PATTERN,
    SUPPORTED_CURRENCIES,
)


def _check_currency(value: object) -> str:
    if not isinstance(value, str) or value.strip().upper() not in SUPPORTED_CURRENCIES:
        raise ValueError(f"Unsupported currency. Use one of: {', '.join(sorted(SUPPORTED_CURRENCIES))}")
    return value.strip().upper()


Currency = Annotated[str, BeforeValidator(_check_currency)]
# Up to 2 decimal places, e.g. 37.50
Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
NonNegativeMoney = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Category = Literal[tuple(CATEGORIES)]  # type: ignore[valid-type]
Kind = Literal["expense", "income"]
Frequency = Literal["weekly", "monthly", "yearly"]
Month = Annotated[str, StringConstraints(pattern=MONTH_PATTERN)]


# --- users ------------------------------------------------------------------

Password = Annotated[str, Field(min_length=8, max_length=128)]


class UserCreate(BaseModel):
    email: EmailStr
    password: Password
    home_currency: Currency = DEFAULT_HOME_CURRENCY
    local_currency: Currency = DEFAULT_LOCAL_CURRENCY


class UserOut(BaseModel):
    id: int
    email: str
    home_currency: str
    local_currency: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ForgotPassword(BaseModel):
    email: EmailStr


class ResetPassword(BaseModel):
    token: Annotated[str, Field(max_length=200)]
    password: Password


# --- accounts ---------------------------------------------------------------

class AccountCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    currency: Currency
    opening_balance: Money = Decimal("0")


class AccountOut(BaseModel):
    id: int
    name: str
    currency: str
    opening_balance: Decimal
    balance: Decimal
    # The balance converted at today's rate. None if no rate is available.
    balance_local: Decimal | None
    balance_home: Decimal | None
    local_currency: str
    home_currency: str


# --- transactions -----------------------------------------------------------

class TransactionCreate(BaseModel):
    account_id: int
    kind: Kind
    amount: PositiveMoney  # in the account's currency
    category: Category
    occurred_on: date | None = None  # defaults to today
    note: Annotated[str, Field(max_length=255)] | None = None


class TransactionOut(BaseModel):
    id: int
    account_id: int
    kind: str  # expense, income, transfer_out or transfer_in
    amount: Decimal
    currency: str
    category: str
    occurred_on: date
    note: str | None
    amount_local: Decimal  # converted at the rate on occurred_on
    amount_home: Decimal
    local_currency: str
    home_currency: str
    transfer_id: int | None  # set if this row is part of a transfer (or its fee)
    transfer_account_id: int | None  # the other account in that transfer
    recurring_id: int | None  # set if a recurring item added this row


# --- transfers --------------------------------------------------------------

class TransferCreate(BaseModel):
    from_account_id: int
    to_account_id: int
    amount_sent: PositiveMoney  # in the sending account's currency
    # What actually arrived, in the receiving account's currency.
    # Leave it out to use the market rate.
    amount_received: PositiveMoney | None = None
    fee: NonNegativeMoney = Decimal("0")  # in the sending account's currency
    occurred_on: date | None = None
    note: Annotated[str, Field(max_length=255)] | None = None

    @model_validator(mode="after")
    def different_accounts(self):
        if self.from_account_id == self.to_account_id:
            raise ValueError("Pick two different accounts")
        return self


class TransferOut(BaseModel):
    id: int
    from_account_id: int
    from_account_name: str
    to_account_id: int
    to_account_name: str
    amount_sent: Decimal
    currency_sent: str
    amount_received: Decimal
    currency_received: str
    fee: Decimal  # in currency_sent
    occurred_on: date
    note: str | None
    market_rate: Decimal  # 1 currency_sent = market_rate currency_received, that day
    effective_rate: Decimal  # the rate you actually got
    market_amount: Decimal  # what you'd have received at the market rate
    # How much less you received than at the market rate (in currency_received).
    # This is the cost hidden in the bank's exchange rate. Negative = better than market.
    rate_cost: Decimal
    rate_cost_percent: Decimal


# --- budgets ----------------------------------------------------------------

class BudgetSet(BaseModel):
    amount: PositiveMoney  # in the user's local currency
    start_month: Month | None = None  # defaults to this month


class BudgetStatus(BaseModel):
    category: str
    amount: Decimal
    start_month: str  # when this amount took effect
    spent: Decimal
    remaining: Decimal  # negative when over budget
    percent_used: int
    status: Literal["ok", "near", "over"]


class UnbudgetedSpending(BaseModel):
    category: str
    spent: Decimal


class MonthBudgets(BaseModel):
    month: str
    currency: str  # the user's local currency
    total_budget: Decimal
    total_spent: Decimal  # only in categories that have a budget
    budgets: list[BudgetStatus]
    unbudgeted: list[UnbudgetedSpending]


# --- recurring --------------------------------------------------------------

class RecurringCreate(BaseModel):
    account_id: int
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    kind: Kind = "expense"
    amount: PositiveMoney  # in the account's currency
    category: Category
    frequency: Frequency
    start_on: date  # the next time it's due


class RecurringOut(BaseModel):
    id: int
    name: str
    account_id: int
    account_name: str
    kind: str
    amount: Decimal
    currency: str
    category: str
    frequency: Frequency
    next_due: date


# --- forecast ---------------------------------------------------------------

class ForecastMonth(BaseModel):
    month: str
    income: Decimal
    recurring: Decimal
    everyday: Decimal  # what's left of the budgets after recurring expenses
    lowest_balance: Decimal
    end_balance: Decimal


class ForecastOut(BaseModel):
    currency: str  # the user's local currency
    today: date
    balance: Decimal  # all accounts, at today's rate
    runs_out_on: date | None  # first day below zero. None = not within months_checked
    months_checked: int
    has_plan: bool  # False if there are no budgets or recurring items to work with
    months: list[ForecastMonth]
    not_counted: list[UnbudgetedSpending]  # last 90 days, categories the forecast can't see


# --- summary ----------------------------------------------------------------

class CategoryTotal(BaseModel):
    category: str
    total_local: Decimal
    total_home: Decimal


class MonthSummary(BaseModel):
    month: str
    local_currency: str
    home_currency: str
    income_local: Decimal
    income_home: Decimal
    expenses_local: Decimal
    expenses_home: Decimal
    net_local: Decimal
    net_home: Decimal
    expenses_by_category: list[CategoryTotal]


# --- rates ------------------------------------------------------------------

class RateOut(BaseModel):
    from_currency: str
    to_currency: str
    on: date
    rate: Decimal


class RatePoint(BaseModel):
    on: date
    rate: Decimal


class RateHistory(BaseModel):
    from_currency: str
    to_currency: str
    latest: RatePoint
    lowest: RatePoint
    highest: RatePoint
    average: Decimal
    points: list[RatePoint]  # one per weekday, oldest first


class ConversionOut(RateOut):
    amount: Decimal
    converted: Decimal


# --- comparing transfer providers -------------------------------------------

Rate = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=6)]


class Quote(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    fee: NonNegativeMoney = Decimal("0")  # in from_currency, taken out of the amount
    rate: Rate  # what the provider gives for 1 from_currency


class CompareRequest(BaseModel):
    from_currency: Currency
    to_currency: Currency
    amount: PositiveMoney  # everything that leaves your account, fee included
    quotes: Annotated[list[Quote], Field(min_length=1, max_length=10)]

    @model_validator(mode="after")
    def makes_sense(self):
        if self.from_currency == self.to_currency:
            raise ValueError("Pick two different currencies")
        for quote in self.quotes:
            if quote.fee >= self.amount:
                raise ValueError(f"The fee of {quote.name} is as big as the amount you're sending")
        return self


class QuoteResult(BaseModel):
    name: str
    fee: Decimal
    rate: Decimal
    received: Decimal  # in to_currency
    # Fee and rate together, compared with the market rate and no fee. In to_currency.
    total_cost: Decimal
    total_cost_percent: Decimal
    less_than_best: Decimal  # how much less arrives than with the best provider


class CompareResult(BaseModel):
    from_currency: str
    to_currency: str
    amount: Decimal
    market_rate: Decimal
    market_amount: Decimal
    results: list[QuoteResult]  # best first


# --- rate alerts ------------------------------------------------------------

class AlertCreate(BaseModel):
    from_currency: Currency
    to_currency: Currency
    target_rate: Rate

    @model_validator(mode="after")
    def different_currencies(self):
        if self.from_currency == self.to_currency:
            raise ValueError("Pick two different currencies")
        return self


class AlertOut(BaseModel):
    id: int
    from_currency: str
    to_currency: str
    direction: Literal["above", "below"]
    target_rate: Decimal
    active: bool
    triggered_at: datetime | None  # when the email was sent (UTC)
    triggered_rate: Decimal | None
