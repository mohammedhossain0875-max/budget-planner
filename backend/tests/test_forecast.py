from datetime import date

from app.forecast import Flow, Month, simulate
from tests.conftest import signup
from tests.test_budget_api import add, make_account
from tests.test_budgets import set_budget
from tests.test_recurring import recurring

NOV = (date(2026, 11, 1), date(2026, 12, 1))
DEC = (date(2026, 12, 1), date(2027, 1, 1))
NOV_30 = date(2026, 11, 30)


def forecast(client, headers):
    response = client.get("/forecast", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


# --- the simulation itself ---

def test_budget_is_spread_over_the_month():
    # 310 a month in December = 10 a day, so 95 lasts 9 days: Dec 10 is the first day short.
    runs_out, rows = simulate(NOV_30, 95, [Month(*NOV, {"dining": 310}), Month(*DEC, {"dining": 310})], [])
    assert runs_out == date(2026, 12, 10)
    assert [r.everyday for r in rows] == [0, 310]  # nothing left of November


def test_exactly_enough_does_not_run_out():
    runs_out, rows = simulate(NOV_30, 1000, [Month(*DEC, {"dining": 1000})], [])
    assert runs_out is None
    assert rows[-1].end_balance == 0


def test_current_month_only_counts_what_is_left_of_the_budget():
    month = Month(*NOV, {"dining": 300, "books": 50}, already_spent={"dining": 100, "books": 80})
    _, rows = simulate(date(2026, 11, 12), 1000, [month], [])
    assert rows[0].everyday == 200  # books is already over, which doesn't give money back


def test_rent_with_budget_and_recurring_counts_once():
    rent = Flow(date(2026, 12, 1), "expense", "rent", 1200)
    _, rows = simulate(NOV_30, 5000, [Month(*DEC, {"rent": 1200})], [rent])
    assert (rows[0].recurring, rows[0].everyday, rows[0].end_balance) == (1200, 0, 3800)


def test_recurring_income_extends_the_money():
    income = Flow(date(2026, 12, 5), "income", "family support", 400)
    months = [Month(*DEC, {"dining": 310})]
    assert simulate(NOV_30, 95, months, [])[0] == date(2026, 12, 10)
    assert simulate(NOV_30, 95, months, [income])[0] is None


def test_short_for_a_few_days_before_income_arrives():
    flows = [
        Flow(date(2026, 12, 1), "expense", "rent", 1200),
        Flow(date(2026, 12, 5), "income", "family support", 1500),
    ]
    runs_out, rows = simulate(NOV_30, 1000, [Month(*DEC, {})], flows)
    assert runs_out == date(2026, 12, 1)
    assert (rows[0].lowest_balance, rows[0].end_balance) == (-200, 1300)


def test_already_below_zero():
    assert simulate(NOV_30, -1, [Month(*DEC, {})], [])[0] == NOV_30


# --- through the API ("today" is 2026-11-12) ---

def test_forecast_from_budgets_and_recurring(client):
    headers = signup(client)
    account_id = make_account(client, headers, opening="3000")["id"]
    recurring(client, headers, account_id, amount="1000", start_on="2026-12-01")
    set_budget(client, headers, "1000", category="rent")
    set_budget(client, headers, "300")
    add(client, headers, account_id, "120")

    body = forecast(client, headers)
    assert body["balance"] == "2880.00"
    # November: 180 left of groceries + the 1000 rent budget (nothing paid yet this month).
    assert body["months"][0] == {
        "month": "2026-11", "income": "0.00", "recurring": "0.00", "everyday": "1180.00",
        "lowest_balance": "1700.00", "end_balance": "1700.00",
    }
    assert body["months"][1]["recurring"] == "1000.00"
    assert body["months"][1]["everyday"] == "300.00"
    assert body["runs_out_on"] == "2027-01-01"  # 400 left, then rent
    assert body["months"][-1]["month"] == "2027-01"


def test_planned_budget_change_is_used(client):
    headers = signup(client)
    make_account(client, headers, opening="10000")
    set_budget(client, headers, "300")
    set_budget(client, headers, "500", start_month="2027-01")
    months = forecast(client, headers)["months"]
    assert [m["everyday"] for m in months[1:3]] == ["300.00", "500.00"]


def test_balances_in_two_currencies(client):
    headers = signup(client)
    make_account(client, headers, opening="100")
    make_account(client, headers, name="Al Rajhi", currency="SAR", opening="375")
    assert forecast(client, headers)["balance"] == "240.00"  # 100 + 375 * 1.40 / 3.75


def test_warns_about_spending_it_cannot_see(client):
    headers = signup(client)
    account_id = make_account(client, headers, opening="1000")["id"]
    add(client, headers, account_id, "50", category="dining")
    add(client, headers, account_id, "20")
    add(client, headers, account_id, "900", category="rent", occurred_on="2026-10-01")
    set_budget(client, headers, "300")
    recurring(client, headers, account_id, start_on="2026-12-01")
    assert forecast(client, headers)["not_counted"] == [{"category": "dining", "spent": "50.00"}]


def test_nothing_set_up_yet(client):
    headers = signup(client)
    body = forecast(client, headers)
    assert body["has_plan"] is False
    assert body["runs_out_on"] is None
    assert len(body["months"]) == body["months_checked"] == 24
