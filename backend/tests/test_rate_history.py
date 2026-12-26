from datetime import date
from decimal import Decimal

import pytest

from app.rates import RateUnavailable
from tests.conftest import TODAY

NOV_2 = date(2026, 11, 2)  # a Monday. TODAY is Thursday Nov 12.


def november(first=2, last=12):
    """Working days only, like the real API: 1.30 on Nov 2, 1.31 on Nov 3..."""
    days = [date(2026, 11, d) for d in range(first, last + 1)]
    return {d: Decimal("1.28") + Decimal(d.day) / 100 for d in days if d.weekday() < 5}


def test_one_point_per_weekday(rate_service, fetcher):
    fetcher.range_rates = november()
    points = rate_service.history("SAR", "CAD", NOV_2, TODAY)
    assert [day.day for day, _ in points] == [2, 3, 4, 5, 6, 9, 10, 11, 12]
    assert points[0][1] == Decimal("1.30") / Decimal("3.75")
    assert fetcher.range_calls == [("CAD", NOV_2, TODAY)]  # one request, not one per day


def test_second_time_only_asks_for_today(rate_service, fetcher):
    fetcher.range_rates = november()
    first = rate_service.history("SAR", "CAD", NOV_2, TODAY)
    assert rate_service.history("SAR", "CAD", NOV_2, TODAY) == first
    assert fetcher.range_calls[1:] == [("CAD", TODAY, TODAY)]


def test_unpublished_days_are_asked_for_again(rate_service, fetcher):
    # The API is behind: nothing after Nov 10 yet. Nov 11 must not be saved as a guess.
    fetcher.range_rates = november(last=10)
    assert rate_service.history("SAR", "CAD", NOV_2, TODAY)[-1][0] == date(2026, 11, 10)
    fetcher.range_rates = november()
    assert rate_service.history("SAR", "CAD", NOV_2, TODAY)[-1][0] == TODAY
    assert fetcher.range_calls[1] == ("CAD", date(2026, 11, 11), TODAY)


def test_offline_shows_what_is_saved(rate_service, fetcher):
    fetcher.range_rates = november()
    rate_service.history("SAR", "CAD", NOV_2, TODAY)
    fetcher.offline = True
    assert len(rate_service.history("SAR", "CAD", date(2026, 10, 1), TODAY)) == 9


def test_offline_with_nothing_saved_raises(rate_service, fetcher):
    fetcher.offline = True
    with pytest.raises(RateUnavailable):
        rate_service.history("SAR", "CAD", NOV_2, TODAY)


def test_two_pegged_currencies_need_no_api(rate_service, fetcher):
    points = rate_service.history("SAR", "AED", NOV_2, TODAY)
    assert {rate for _, rate in points} == {Decimal("3.6725") / Decimal("3.75")}
    assert fetcher.range_calls == []


def test_endpoint_summarizes_the_period(client, fetcher):
    fetcher.range_rates = november()
    body = client.get("/rates/history", params={"from": "USD", "to": "CAD", "days": 10}).json()
    assert body["points"][0] == {"on": "2026-11-02", "rate": "1.300000"}
    assert body["lowest"] == {"on": "2026-11-02", "rate": "1.300000"}
    assert body["highest"] == body["latest"] == {"on": "2026-11-12", "rate": "1.400000"}
    assert body["average"] == "1.348889"


def test_endpoint_validates_input(client):
    def status(**params):
        return client.get("/rates/history", params={"from": "SAR", "to": "CAD", **params}).status_code

    assert status(days=5000) == 422
    assert status(days=0) == 422
    assert status(to="XYZ") == 422
