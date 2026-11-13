from tests.conftest import signup


def make_account(client, headers, name="RBC chequing", currency="CAD", opening="0"):
    response = client.post(
        "/accounts", headers=headers, json={"name": name, "currency": currency, "opening_balance": opening}
    )
    assert response.status_code == 201, response.text
    return response.json()


def add(client, headers, account_id, amount, kind="expense", category="groceries", **extra):
    return client.post(
        "/transactions",
        headers=headers,
        json={"account_id": account_id, "kind": kind, "amount": amount, "category": category, **extra},
    )


def test_account_balance_shown_in_both_currencies(client):
    headers = signup(client)
    account = make_account(client, headers, name="Al Rajhi", currency="SAR", opening="10000")
    assert account["balance"] == "10000.00"
    assert account["balance_home"] == "10000.00"
    # 10000 SAR * (1.40 / 3.75) = 3733.333... CAD
    assert account["balance_local"] == "3733.33"


def test_expense_converted_at_the_rate_on_its_date(client):
    headers = signup(client)
    account = make_account(client, headers, opening="500")

    today = add(client, headers, account["id"], "50.00").json()
    # 50 CAD * 3.75 / 1.40 = 133.928... SAR
    assert today["amount_local"] == "50.00"
    assert today["amount_home"] == "133.93"

    october = add(client, headers, account["id"], "50.00", occurred_on="2026-10-01").json()
    assert october["amount_home"] == "150.00"  # rate was 3.00 SAR per CAD that day

    balance = client.get(f"/accounts/{account['id']}", headers=headers).json()["balance"]
    assert balance == "400.00"


def test_income_adds_to_balance(client):
    headers = signup(client)
    account = make_account(client, headers, opening="100")
    add(client, headers, account["id"], "250.50", kind="income", category="salary")
    assert client.get(f"/accounts/{account['id']}", headers=headers).json()["balance"] == "350.50"


def test_invalid_transactions_rejected(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    assert add(client, headers, account_id, "0").status_code == 422  # must be positive
    assert add(client, headers, account_id, "-5").status_code == 422
    assert add(client, headers, account_id, "1.999").status_code == 422  # max 2 decimals
    assert add(client, headers, account_id, "5", category="lottery").status_code == 422
    assert add(client, headers, account_id, "5", kind="refund").status_code == 422
    assert add(client, headers, account_id, "5", occurred_on="2026-12-25").status_code == 422  # future
    assert add(client, headers, 9999, "5").status_code == 404


def test_users_cannot_see_each_others_data(client):
    faris = signup(client, email="faris@example.com")
    other = signup(client, email="other@example.com")
    account_id = make_account(client, faris)["id"]
    transaction_id = add(client, faris, account_id, "10").json()["id"]

    assert client.get(f"/accounts/{account_id}", headers=other).status_code == 404
    assert client.get(f"/transactions/{transaction_id}", headers=other).status_code == 404
    assert add(client, other, account_id, "10").status_code == 404
    assert client.delete(f"/accounts/{account_id}", headers=other).status_code == 404
    assert client.get("/accounts", headers=other).json() == []
    assert client.get("/transactions", headers=other).json() == []


def test_list_transactions_with_filters(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    add(client, headers, account_id, "10", category="groceries")
    add(client, headers, account_id, "20", category="transit")
    add(client, headers, account_id, "30", category="groceries", occurred_on="2026-10-01")

    assert len(client.get("/transactions", headers=headers).json()) == 3
    november = client.get("/transactions?month=2026-11", headers=headers).json()
    assert sorted(t["amount"] for t in november) == ["10.00", "20.00"]
    groceries = client.get("/transactions?category=groceries", headers=headers).json()
    assert [t["occurred_on"] for t in groceries] == ["2026-11-12", "2026-10-01"]  # newest first
    assert client.get("/transactions?month=2026-13", headers=headers).status_code == 422


def test_month_summary(client):
    headers = signup(client)
    account_id = make_account(client, headers, opening="5000")["id"]
    add(client, headers, account_id, "1400", category="rent")
    add(client, headers, account_id, "140", category="groceries")
    add(client, headers, account_id, "14", category="groceries")
    add(client, headers, account_id, "700", kind="income", category="salary")
    add(client, headers, account_id, "999", category="rent", occurred_on="2026-10-01")  # other month

    summary = client.get("/summary?month=2026-11", headers=headers).json()
    assert summary["expenses_local"] == "1554.00"
    assert summary["income_local"] == "700.00"
    assert summary["net_local"] == "-854.00"
    # 1 CAD = 3.75/1.40 SAR: 1400 -> 3750.00, 140 -> 375.00, 14 -> 37.50
    assert summary["expenses_home"] == "4162.50"
    assert [c["category"] for c in summary["expenses_by_category"]] == ["rent", "groceries"]
    assert summary["expenses_by_category"][1]["total_home"] == "412.50"

    # Defaults to the current month
    assert client.get("/summary", headers=headers).json()["month"] == "2026-11"


def test_deleting_account_deletes_its_transactions(client):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]
    add(client, headers, account_id, "10")
    assert client.delete(f"/accounts/{account_id}", headers=headers).status_code == 204
    assert client.get("/transactions", headers=headers).json() == []


def test_rates_endpoints(client):
    rate = client.get("/rates?from=SAR&to=CAD").json()
    assert rate["on"] == "2026-11-12"
    convert = client.get("/rates/convert?amount=375&from=SAR&to=CAD").json()
    assert convert["converted"] == "140.00"  # 375 SAR = 100 USD = 140 CAD
    assert client.get("/rates?from=SAR&to=XYZ").status_code == 422


def test_rate_unavailable_returns_503(client, fetcher):
    headers = signup(client)
    fetcher.offline = True  # offline from the start, so no rate was ever saved
    account = make_account(client, headers)
    # Accounts still work, just without the converted balance
    assert account["balance"] == "0.00"
    assert account["balance_home"] is None
    assert add(client, headers, account["id"], "10").status_code == 503


def test_api_down_later_uses_saved_rate(client, fetcher):
    headers = signup(client)
    account_id = make_account(client, headers)["id"]  # this saves today's rate
    fetcher.offline = True
    response = add(client, headers, account_id, "50.00")
    assert response.status_code == 201
    assert response.json()["amount_home"] == "133.93"
