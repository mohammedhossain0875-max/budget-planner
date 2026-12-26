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
from datetime import date, timedelta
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

# Same idea for a whole period: (currency, start, end) -> {working day: units per 1 USD}.
RangeFetcher = Callable[[str, date, date], dict[date, Decimal]]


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


def fetch_frankfurter_range(currency: str, start: date, end: date) -> dict[date, Decimal]:
    """Every working day's rate in one request (instead of one request per day).

    If `start` is a weekend or holiday, the API begins at the working day before it.
    """
    response = httpx.get(
        f"{FRANKFURTER_URL}/{start.isoformat()}..{end.isoformat()}",
        params={"from": "USD", "to": currency},
        timeout=15,
        follow_redirects=True,
    )
    response.raise_for_status()
    data = json.loads(response.text, parse_float=Decimal)
    return {date.fromisoformat(day): Decimal(rates[currency]) for day, rates in data["rates"].items()}


class RateService:
    def __init__(
        self,
        db: Session,
        fetcher: Fetcher = fetch_frankfurter,
        today: Callable[[], date] = date.today,
        range_fetcher: RangeFetcher = fetch_frankfurter_range,
    ):
        # The fetchers and today are parameters so tests can swap in fakes
        # (no internet needed, and "today" stays fixed).
        self.db = db
        self.fetcher = fetcher
        self.today = today
        self.range_fetcher = range_fetcher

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

    def history(self, from_currency: str, to_currency: str, start: date, end: date) -> list[tuple[date, Decimal]]:
        """The rate on each weekday from `start` to `end`, oldest first."""
        end = min(end, self.today())
        from_rates = self._daily_units(from_currency, start, end)
        to_rates = self._daily_units(to_currency, start, end)
        points = [
            (day, to_rates[day] / from_rates[day])
            for day in sorted(from_rates.keys() & to_rates.keys())
            if day.weekday() < 5  # no new rates on weekends
        ]
        if not points:
            raise RateUnavailable(f"No rate history available for {from_currency} to {to_currency}")
        return points

    def _daily_units(self, currency: str, start: date, end: date) -> dict[date, Decimal]:
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        if currency == "USD" or currency in PEGGED_TO_USD:
            return dict.fromkeys(days, PEGGED_TO_USD.get(currency, Decimal(1)))

        saved = self._saved_range(currency, start, end)
        # Only ask for the part we don't have. Today is always asked for again (see units_per_usd).
        first_missing = next((day for day in days if day not in saved or day == self.today()), None)
        if first_missing is None:
            return saved
        try:
            fetched = self.range_fetcher(currency, first_missing, end)
        except (httpx.HTTPError, KeyError, ValueError):
            return saved  # API down: show whatever part of the history we have
        self._save_range(currency, fetched)
        return self._saved_range(currency, start, end)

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

    def _saved_range(self, currency: str, start: date, end: date) -> dict[date, Decimal]:
        rows = self.db.execute(
            select(ExchangeRate.rate_date, ExchangeRate.units_per_usd).where(
                ExchangeRate.currency == currency,
                ExchangeRate.rate_date >= start,
                ExchangeRate.rate_date <= end,
            )
        )
        return {day: Decimal(value) for day, value in rows}

    def _save_range(self, currency: str, fetched: dict[date, Decimal]) -> None:
        if not fetched:
            return
        first, last = min(fetched), max(fetched)
        already_saved = self._saved_range(currency, first, last)
        rate = fetched[first]
        for i in range((last - first).days + 1):
            day = first + timedelta(days=i)
            # Weekends and holidays keep the last working day's rate, so they
            # don't look like missing days next time.
            rate = fetched.get(day, rate)
            if day not in already_saved:
                self.db.add(
                    ExchangeRate(currency=currency, rate_date=day, units_per_usd=str(rate), source="frankfurter")
                )
        self.db.commit()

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
