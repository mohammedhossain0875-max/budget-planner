from datetime import date

import pytest
from sqlalchemy import text

from app.models import RecurringItem
from app.recurring import next_date
from tests.conftest import TODAY, signup
from tests.test_budget_api import make_account

# "Today" in tests is 2026-11-12.


def recurring(client, headers, account_id, amount="1200", category="rent", start_on="2026-11-12", **extra):
    return client.post("/recurring", headers=headers, json={
        "account_id": account_id, "name": "Rent", "amount": amount, "category": category,
        "frequency": "monthly", "start_on": start_on, **extra,
    })


def transactions(client, headers):
    return client.get("/transactions", headers=headers).json()


def pretend_due_since(session_factory, day, start_on=None):
    """As if the item was created earlier and the app wasn't opened since `day`."""
    with session_factory() as db:
        item = db.query(RecurringItem).one()
        item.next_due, item.start_on = day, start_on or day
        db.commit()


def dates(start, frequency, count):
    result = [start]
    while len(result) < count:
        result.append(next_date(start, frequency, result[-1]))
    return result


def test_monthly_on_the_31st_does_not_drift():
    assert dates(date(2026, 12, 31), "monthly", 4) == [
        date(2026, 12, 31), date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31),
    ]


def test_yearly_on_leap_day():
    assert dates(date(2028, 2, 29), "yearly", 5)[-2:] == [date(2031, 2, 28), date(2032, 2, 29)]


def test_weekly():
    assert dates(date(2026, 12, 28), "weekly", 2)[1] == date(2027, 1, 4)


def test_due_today_is_added_once(client):
    headers = signup(client)
    account_id = make_account(client, headers, opening="5000")["id"]
    item = recurring(client, headers, account_id).json()
    assert item["next_due"] == "2026-12-12"

    for _ in range(3):
        rows = transactions(client, headers)
    assert len(rows) == 1
    assert rows[0]["amount"] == "1200.00"
    assert rows[0]["note"] == "Rent"
    assert rows[0]["recurring_id"] == item["id"]
    assert client.get(f"/accounts/{account_id}", headers=headers).json()["balance"] == "3800.00"


def test_future_item_waits(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    assert recurring(client, headers, account_id, start_on="2026-11-13").status_code == 201
    assert transactions(client, headers) == []


def test_missed_dates_are_caught_up_at_each_dates_rate(client, session_factory):
    headers = signup(client)
    account_id = make_account(client, headers, opening="5000")["id"]
    recurring(client, headers, account_id, amount="100", start_on="2026-12-01")
    pretend_due_since(session_factory, date(2026, 10, 12))

    rows = transactions(client, headers)
    assert [(r["occurred_on"], r["amount_home"]) for r in rows] == [
        ("2026-11-12", "267.86"),  # 3.75 / 1.40
        ("2026-10-12", "300.00"),  # 3.75 / 1.25
    ]


@pytest.mark.parametrize("path", ["/accounts", "/summary", "/budgets", "/recurring", "/forecast"])
def test_every_page_catches_up(client, session_factory, path):
    headers = signup(client)
    account_id = make_account(client, headers, opening="5000")["id"]
    recurring(client, headers, account_id, start_on="2026-12-01")
    pretend_due_since(session_factory, TODAY)
    client.get(path, headers=headers)
    with session_factory() as db:
        assert db.query(RecurringItem).one().next_due == date(2026, 12, 12)


def test_deleted_payment_is_not_added_again(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    recurring(client, headers, account_id)
    row = transactions(client, headers)[0]
    assert client.delete(f"/transactions/{row['id']}", headers=headers).status_code == 204
    assert transactions(client, headers) == []


def test_no_exchange_rate_waits_instead_of_failing(client, session_factory, fetcher):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    recurring(client, headers, account_id, start_on="2026-12-01")
    pretend_due_since(session_factory, date(2026, 10, 1))
    with session_factory() as db:
        db.execute(text("DELETE FROM exchange_rates"))
        db.commit()
    fetcher.offline = True
    assert transactions(client, headers) == []
    fetcher.offline = False
    assert len(transactions(client, headers)) == 2


def test_stopping_keeps_past_transactions(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    item = recurring(client, headers, account_id).json()
    assert client.delete(f"/recurring/{item['id']}", headers=headers).status_code == 204
    assert client.get("/recurring", headers=headers).json() == []
    rows = transactions(client, headers)
    assert len(rows) == 1 and rows[0]["recurring_id"] is None


def test_deleting_the_account_deletes_its_items(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    recurring(client, headers, account_id)
    assert client.delete(f"/accounts/{account_id}", headers=headers).status_code == 204
    assert client.get("/recurring", headers=headers).json() == []


def test_invalid_items_rejected(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    assert recurring(client, headers, account_id, start_on="2026-11-11").status_code == 422
    assert recurring(client, headers, account_id, start_on="2036-01-01").status_code == 422
    assert recurring(client, headers, account_id, amount="0").status_code == 422
    assert recurring(client, headers, account_id, frequency="hourly").status_code == 422
    assert recurring(client, headers, account_id, name="  ").status_code == 422


def test_items_are_private(client):
    mine = signup(client)
    account_id = make_account(client, mine)["id"]
    item = recurring(client, mine, account_id).json()
    other = signup(client, email="other@example.com")
    assert client.get("/recurring", headers=other).json() == []
    assert client.delete(f"/recurring/{item['id']}", headers=other).status_code == 404
    assert recurring(client, other, account_id).status_code == 404
