"""Exchange rates.

Design decisions (chosen in week 1):
1. SAR comes from the official peg (3.75 SAR = 1 USD), because the free
   Frankfurter API (European Central Bank data) has no riyal. Every other
   currency is fetched as "units per 1 USD", so any pair can be derived:
       rate(CAD -> SAR) = (SAR per USD) / (CAD per USD)
2. If the API is down, fall back to the most recent rate we have saved.
3. Expenses are converted with the rate ON THEIR DATE (see routers/transactions.py).
"""

import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExchangeRate

FRANKFURTER_URL = "https://api.frankfurter.app"

# Currencies with an official fixed rate to the US dollar (not in Frankfurter).
PEGGED_TO_USD = {
    "SAR": Decimal("3.75"),  # Saudi riyal
    "AED": Decimal("3.6725"),  # UAE dirham
    "QAR": Decimal("3.64"),  # Qatari riyal
}


class RateUnavailable(Exception):
    """No rate from the API and nothing saved to fall back on."""


# A fetcher takes (currency, date or None for latest) and returns
# (the date the rate is actually for, units of currency per 1 USD).
Fetcher = Callable[[str, date | None], tuple[date, Decimal]]


def fetch_frankfurter(currency: str, on_date: date | None) -> tuple[date, Decimal]:
    path = on_date.isoformat() if on_date else "latest"
    response = httpx.get(
        f"{FRANKFURTER_URL}/{path}",
        params={"from": "USD", "to": currency},
        timeout=10,
        follow_redirects=True,
    )
    response.raise_for_status()
    # parse_float=Decimal keeps the exact digits instead of turning them into floats.
    data = json.loads(response.text, parse_float=Decimal)
    # On weekends/holidays the API returns the last working day's rate and says which day.
    return date.fromisoformat(data["date"]), Decimal(data["rates"][currency])


class RateService:
    def __init__(
        self,
        db: Session,
        fetcher: Fetcher = fetch_frankfurter,
        today: Callable[[], date] = date.today,
    ):
        # fetcher and today are parameters so tests can swap in fakes
        # (no internet needed, and "today" stays fixed).
        self.db = db
        self.fetcher = fetcher
        self.today = today

    def rate(self, from_currency: str, to_currency: str, on_date: date) -> Decimal:
        """How many `to_currency` you get for 1 `from_currency` on `on_date`."""
        if from_currency == to_currency:
            return Decimal(1)
        return self.units_per_usd(to_currency, on_date) / self.units_per_usd(from_currency, on_date)

    def units_per_usd(self, currency: str, on_date: date) -> Decimal:
        if currency == "USD":
            return Decimal(1)
        if currency in PEGGED_TO_USD:
            return PEGGED_TO_USD[currency]

        on_date = min(on_date, self.today())
        is_today = on_date == self.today()

        # 1. Already saved for this exact date? Past rates never change, so reuse them.
        #    Today's rate is re-fetched, because the API publishes it once a day.
        if not is_today:
            cached = self._saved_rate(currency, on_date)
            if cached is not None:
                return cached

        # 2. Ask the API.
        try:
            actual_date, rate = self.fetcher(currency, None if is_today else on_date)
        except (httpx.HTTPError, KeyError, ValueError):
            # 3. API failed: use the most recent rate we saved on or before that date.
            fallback = self._latest_saved_rate(currency, on_date)
            if fallback is None:
                raise RateUnavailable(f"No exchange rate available for {currency} on {on_date}")
            return fallback

        self._save(currency, actual_date, rate)
        if not is_today and actual_date != on_date:
            # e.g. a Saturday: also save it under Saturday so we don't ask again.
            self._save(currency, on_date, rate)
        return rate

    # --- database helpers ---------------------------------------------------

    def _saved_rate(self, currency: str, on_date: date) -> Decimal | None:
        value = self.db.scalar(
            select(ExchangeRate.units_per_usd).where(
                ExchangeRate.currency == currency, ExchangeRate.rate_date == on_date
            )
        )
        return Decimal(value) if value is not None else None

    def _latest_saved_rate(self, currency: str, on_or_before: date) -> Decimal | None:
        value = self.db.scalar(
            select(ExchangeRate.units_per_usd)
            .where(ExchangeRate.currency == currency, ExchangeRate.rate_date <= on_or_before)
            .order_by(ExchangeRate.rate_date.desc())
            .limit(1)
        )
        return Decimal(value) if value is not None else None

    def _save(self, currency: str, rate_date: date, rate: Decimal) -> None:
        existing = self.db.scalar(
            select(ExchangeRate).where(
                ExchangeRate.currency == currency, ExchangeRate.rate_date == rate_date
            )
        )
        if existing:
            existing.units_per_usd = str(rate)
        else:
            self.db.add(
                ExchangeRate(
                    currency=currency,
                    rate_date=rate_date,
                    units_per_usd=str(rate),
                    source="frankfurter",
                )
            )
        self.db.commit()
