"""Transfers between your own accounts.

Fake rates (see conftest.py) on 2026-11-12: 1 USD = 1.40 CAD = 3.75 SAR,
so 1 SAR = 0.37333... CAD, and 7500 SAR = 2800.00 CAD at the market rate.
"""

from tests.conftest import signup
from tests.test_budget_api import add, make_account


def setup_accounts(client):
    headers = signup(client)
    rajhi = make_account(client, headers, name="Al Rajhi", currency="SAR", opening="20000")
    rbc = make_account(client, headers, name="RBC", currency="CAD", opening="0")
    return headers, rajhi["id"], rbc["id"]


def send(client, headers, from_id, to_id, sent, received=None, **extra):
    body = {"from_account_id": from_id, "to_account_id": to_id, "amount_sent": sent, **extra}
    if received is not None:
        body["amount_received"] = received
    return client.post("/transfers", headers=headers, json=body)


def balance(client, headers, account_id):
    return client.get(f"/accounts/{account_id}", headers=headers).json()["balance"]


def test_transfer_moves_money_and_shows_the_real_rate(client):
    headers, rajhi, rbc = setup_accounts(client)
    response = send(client, headers, rajhi, rbc, "7500", "2780", fee="25", note="Tuition money")
    assert response.status_code == 201, response.text
    t = response.json()

    assert t["currency_sent"] == "SAR" and t["currency_received"] == "CAD"
    assert t["market_amount"] == "2800.00"  # what the market rate would have given
    assert t["rate_cost"] == "20.00"  # the bank's rate cost 20 CAD...
    assert t["rate_cost_percent"] == "0.71"  # ...or 0.71%
    assert t["effective_rate"] == "0.370667"
    assert t["fee"] == "25.00"

    assert balance(client, headers, rajhi) == "12475.00"  # 20000 - 7500 - 25 fee
    assert balance(client, headers, rbc) == "2780.00"


def test_transfer_is_not_spending_or_income_but_the_fee_is(client):
    headers, rajhi, rbc = setup_accounts(client)
    send(client, headers, rajhi, rbc, "7500", "2780", fee="25")

    summary = client.get("/summary?month=2026-11", headers=headers).json()
    assert summary["income_local"] == "0.00"
    assert summary["expenses_home"] == "25.00"  # only the fee
    assert summary["expenses_local"] == "9.33"  # 25 SAR in CAD
    assert [c["category"] for c in summary["expenses_by_category"]] == ["fees"]


def test_both_sides_appear_in_history_linked_to_each_other(client):
    headers, rajhi, rbc = setup_accounts(client)
    transfer_id = send(client, headers, rajhi, rbc, "7500", "2780", fee="25").json()["id"]

    rows = {r["kind"]: r for r in client.get("/transactions", headers=headers).json()}
    assert set(rows) == {"transfer_out", "transfer_in", "expense"}
    assert rows["transfer_out"]["account_id"] == rajhi
    assert rows["transfer_out"]["transfer_account_id"] == rbc
    assert rows["transfer_in"]["account_id"] == rbc
    assert rows["transfer_in"]["transfer_account_id"] == rajhi
    assert rows["transfer_in"]["amount"] == "2780.00"
    assert rows["expense"]["category"] == "fees"
    assert all(r["transfer_id"] == transfer_id for r in rows.values())


def test_received_amount_defaults_to_market_rate(client):
    headers, rajhi, rbc = setup_accounts(client)
    t = send(client, headers, rajhi, rbc, "7500").json()
    assert t["amount_received"] == "2800.00"
    assert t["rate_cost"] == "0.00"
    assert t["fee"] == "0.00"
    kinds = [r["kind"] for r in client.get("/transactions", headers=headers).json()]
    assert sorted(kinds) == ["transfer_in", "transfer_out"]  # no fee row


def test_cannot_delete_one_side_only(client):
    headers, rajhi, rbc = setup_accounts(client)
    send(client, headers, rajhi, rbc, "100", "37")
    row_id = client.get("/transactions", headers=headers).json()[0]["id"]
    response = client.delete(f"/transactions/{row_id}", headers=headers)
    assert response.status_code == 409


def test_deleting_transfer_removes_both_sides_and_fee(client):
    headers, rajhi, rbc = setup_accounts(client)
    transfer_id = send(client, headers, rajhi, rbc, "7500", "2780", fee="25").json()["id"]
    assert client.delete(f"/transfers/{transfer_id}", headers=headers).status_code == 204
    assert client.get("/transactions", headers=headers).json() == []
    assert balance(client, headers, rajhi) == "20000.00"
    assert balance(client, headers, rbc) == "0.00"


def test_deleting_an_account_removes_its_transfers_on_both_sides(client):
    headers, rajhi, rbc = setup_accounts(client)
    send(client, headers, rajhi, rbc, "7500", "2780", fee="25")
    add(client, headers, rajhi, "100", category="groceries")  # unrelated expense stays
    assert client.delete(f"/accounts/{rbc}", headers=headers).status_code == 204
    assert client.get("/transfers", headers=headers).json() == []
    assert balance(client, headers, rajhi) == "19900.00"
    assert [r["category"] for r in client.get("/transactions", headers=headers).json()] == ["groceries"]


def test_invalid_transfers_rejected(client):
    headers, rajhi, rbc = setup_accounts(client)
    assert send(client, headers, rajhi, rajhi, "10").status_code == 422  # same account
    assert send(client, headers, rajhi, rbc, "0").status_code == 422
    assert send(client, headers, rajhi, rbc, "10", fee="-1").status_code == 422
    assert send(client, headers, rajhi, rbc, "10", "0").status_code == 422
    assert send(client, headers, rajhi, rbc, "10", occurred_on="2027-01-01").status_code == 422
    assert send(client, headers, rajhi, 9999, "10").status_code == 404


def test_other_users_cannot_touch_your_transfers(client):
    headers, rajhi, rbc = setup_accounts(client)
    transfer_id = send(client, headers, rajhi, rbc, "100").json()["id"]
    other = signup(client, email="other@example.com")
    other_account = make_account(client, other, currency="CAD")["id"]

    assert client.get("/transfers", headers=other).json() == []
    assert client.get(f"/transfers/{transfer_id}", headers=other).status_code == 404
    assert client.delete(f"/transfers/{transfer_id}", headers=other).status_code == 404
    # Can't send money out of, or into, someone else's account
    assert send(client, other, rajhi, other_account, "10").status_code == 404
    assert send(client, other, other_account, rbc, "10").status_code == 404


def test_list_transfers_filters(client):
    headers, rajhi, rbc = setup_accounts(client)
    cash = make_account(client, headers, name="Cash", currency="CAD")["id"]
    send(client, headers, rajhi, rbc, "100")
    send(client, headers, rbc, cash, "20", occurred_on="2026-10-01")

    assert len(client.get("/transfers", headers=headers).json()) == 2
    assert len(client.get("/transfers?month=2026-10", headers=headers).json()) == 1
    assert len(client.get(f"/transfers?account_id={cash}", headers=headers).json()) == 1
    assert len(client.get(f"/transfers?account_id={rbc}", headers=headers).json()) == 2


def test_family_support_replaces_transfer_category(client):
    categories = client.get("/categories").json()
    assert "transfer" not in categories
    assert "family support" in categories and "fees" in categories
