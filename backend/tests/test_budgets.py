from tests.conftest import signup
from tests.test_budget_api import add, make_account

# "Today" in tests is 2026-11-12.


def set_budget(client, headers, amount, category="groceries", **extra):
    response = client.put(f"/budgets/{category}", headers=headers, json={"amount": amount, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def get_month(client, headers, month="2026-11"):
    response = client.get("/budgets", headers=headers, params={"month": month})
    assert response.status_code == 200, response.text
    return response.json()


def amount_in(client, headers, month):
    budgets = get_month(client, headers, month)["budgets"]
    return budgets[0]["amount"] if budgets else None


def test_budget_compared_with_spending(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    add(client, headers, account_id, "100.00")
    add(client, headers, account_id, "60.50")
    add(client, headers, account_id, "25.00", category="dining")
    add(client, headers, account_id, "500.00", kind="income", category="groceries")  # not spending

    result = set_budget(client, headers, "400")
    assert result == get_month(client, headers)
    assert result["currency"] == "CAD"
    assert result["budgets"] == [{
        "category": "groceries", "amount": "400.00", "start_month": "2026-11",
        "spent": "160.50", "remaining": "239.50", "percent_used": 40, "status": "ok",
    }]
    assert result["unbudgeted"] == [{"category": "dining", "spent": "25.00"}]
    assert (result["total_budget"], result["total_spent"]) == ("400.00", "160.50")


def test_changing_a_budget_does_not_rewrite_the_past(client):
    headers = signup(client)
    set_budget(client, headers, "400", start_month="2026-09")
    set_budget(client, headers, "500", start_month="2026-11")

    assert amount_in(client, headers, "2026-08") is None
    assert amount_in(client, headers, "2026-09") == "400.00"
    assert amount_in(client, headers, "2026-10") == "400.00"
    assert amount_in(client, headers, "2026-11") == "500.00"
    assert amount_in(client, headers, "2027-03") == "500.00"


def test_setting_the_same_month_again_replaces_it(client):
    headers = signup(client)
    set_budget(client, headers, "400")
    set_budget(client, headers, "450")
    assert amount_in(client, headers, "2026-11") == "450.00"


def test_stopping_keeps_earlier_months(client):
    headers = signup(client)
    set_budget(client, headers, "400", start_month="2026-09")
    set_budget(client, headers, "600", start_month="2027-01")  # a change planned for later

    assert client.delete("/budgets/groceries", headers=headers).status_code == 204
    assert amount_in(client, headers, "2026-10") == "400.00"
    assert amount_in(client, headers, "2026-11") is None
    assert amount_in(client, headers, "2027-01") is None
    # Already stopped, and it can be started again.
    assert client.delete("/budgets/groceries", headers=headers).status_code == 404
    set_budget(client, headers, "300", start_month="2026-12")
    assert amount_in(client, headers, "2026-11") is None
    assert amount_in(client, headers, "2026-12") == "300.00"


def test_status_levels(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    set_budget(client, headers, "100")

    def status_after(amount):
        add(client, headers, account_id, amount)
        budget = get_month(client, headers)["budgets"][0]
        return budget["status"], budget["percent_used"], budget["remaining"]

    assert status_after("79.99") == ("ok", 79, "20.01")
    assert status_after("0.01") == ("near", 80, "20.00")
    assert status_after("20.00") == ("near", 100, "0.00")  # exactly on budget isn't over
    assert status_after("0.01") == ("over", 100, "-0.01")


def test_transfers_do_not_use_budget_but_fees_do(client):
    headers = signup(client)
    sar = make_account(client, headers, name="Al Rajhi", currency="SAR", opening="10000")
    cad = make_account(client, headers)
    set_budget(client, headers, "50", category="fees")
    response = client.post("/transfers", headers=headers, json={
        "from_account_id": sar["id"], "to_account_id": cad["id"], "amount_sent": "3750", "fee": "37.50",
    })
    assert response.status_code == 201, response.text
    result = get_month(client, headers)
    assert result["budgets"][0]["spent"] == "14.00"  # 37.50 SAR at 1.40 / 3.75
    assert result["unbudgeted"] == []


def test_category_with_a_space(client):
    headers = signup(client)
    set_budget(client, headers, "200", category="family support")
    assert client.delete("/budgets/family support", headers=headers).status_code == 204


def test_invalid_budgets_rejected(client):
    headers = signup(client)

    def put(category, body):
        return client.put(f"/budgets/{category}", headers=headers, json=body).status_code

    assert put("groceries", {"amount": "0"}) == 422
    assert put("groceries", {"amount": "-5"}) == 422
    assert put("lottery", {"amount": "5"}) == 422
    assert put("groceries", {"amount": "5", "start_month": "2026-13"}) == 422
    assert client.get("/budgets", headers=headers, params={"month": "0000-01"}).status_code == 422


def test_budgets_are_private(client):
    mine = signup(client)
    set_budget(client, mine, "400")
    other = signup(client, email="other@example.com")
    assert get_month(client, other)["budgets"] == []
    assert client.delete("/budgets/groceries", headers=other).status_code == 404
    set_budget(client, other, "999")
    assert amount_in(client, mine, "2026-11") == "400.00"
    assert client.get("/budgets").status_code == 401
