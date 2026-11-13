from datetime import date
from decimal import Decimal

import pytest

from app.rates import RateUnavailable
from tests.conftest import TODAY

OCT_1 = date(2026, 10, 1)


def test_pegged_currencies_never_call_the_api(rate_service, fetcher):
    assert rate_service.rate("USD", "SAR", TODAY) == Decimal("3.75")
    assert rate_service.rate("SAR", "AED", TODAY) == Decimal("3.6725") / Decimal("3.75")
    assert fetcher.calls == []


def test_sar_to_cad_goes_through_usd(rate_service):
    # 1.40 CAD per USD, 3.75 SAR per USD -> 1 CAD = 3.75 / 1.40 SAR
    assert rate_service.rate("CAD", "SAR", TODAY) == Decimal("3.75") / Decimal("1.40")
    assert rate_service.rate("CAD", "SAR", OCT_1) == Decimal("3")


def test_same_currency_is_one(rate_service, fetcher):
    assert rate_service.rate("CAD", "CAD", TODAY) == 1
    assert fetcher.calls == []


def test_past_rates_are_cached(rate_service, fetcher):
    rate_service.rate("CAD", "SAR", OCT_1)
    rate_service.rate("CAD", "SAR", OCT_1)
    assert fetcher.calls == [("CAD", OCT_1)]


def test_todays_rate_is_refetched(rate_service, fetcher):
    # Today's rate can still be published later in the day, so it isn't reused.
    rate_service.rate("CAD", "SAR", TODAY)
    rate_service.rate("CAD", "SAR", TODAY)
    assert fetcher.calls == [("CAD", None), ("CAD", None)]


def test_weekend_uses_last_working_day_and_caches_it(rate_service, fetcher):
    saturday = date(2026, 10, 3)
    assert rate_service.rate("CAD", "SAR", saturday) == Decimal("3")  # Oct 1 rate
    rate_service.rate("CAD", "SAR", saturday)
    assert fetcher.calls == [("CAD", saturday)]


def test_future_date_uses_today(rate_service):
    assert rate_service.rate("CAD", "SAR", date(2027, 1, 1)) == rate_service.rate("CAD", "SAR", TODAY)


def test_api_down_falls_back_to_last_saved_rate(rate_service, fetcher):
    rate_service.rate("CAD", "SAR", OCT_1)  # saves Oct 1
    fetcher.offline = True
    assert rate_service.rate("CAD", "SAR", date(2026, 10, 20)) == Decimal("3")


def test_api_down_with_nothing_saved_raises(rate_service, fetcher):
    fetcher.offline = True
    with pytest.raises(RateUnavailable):
        rate_service.rate("CAD", "SAR", TODAY)


def test_fallback_never_uses_a_rate_from_after_the_date(rate_service, fetcher):
    rate_service.rate("CAD", "SAR", TODAY)  # saves Nov 12 only
    fetcher.offline = True
    with pytest.raises(RateUnavailable):
        rate_service.rate("CAD", "SAR", OCT_1)
