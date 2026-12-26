def compare(client, quotes, amount="3750", **extra):
    return client.post("/rates/compare", json={
        "from_currency": "SAR", "to_currency": "CAD", "amount": amount, "quotes": quotes, **extra,
    })


def test_ranks_by_what_arrives(client):
    # A free transfer with a bad rate loses to one with a fee and a good rate.
    body = compare(client, [
        {"name": "Bank", "fee": "0", "rate": "0.36"},
        {"name": "App", "fee": "37.50", "rate": "0.372"},
    ]).json()
    assert body["market_amount"] == "1400.00"  # 3750 * 1.40 / 3.75
    assert body["results"] == [
        {"name": "App", "fee": "37.50", "rate": "0.372", "received": "1381.05",
         "total_cost": "18.95", "total_cost_percent": "1.35", "less_than_best": "0.00"},
        {"name": "Bank", "fee": "0.00", "rate": "0.36", "received": "1350.00",
         "total_cost": "50.00", "total_cost_percent": "3.57", "less_than_best": "31.05"},
    ]


def test_better_than_market_is_a_negative_cost(client):
    result = compare(client, [{"name": "Promo", "rate": "0.38"}]).json()["results"][0]
    assert result["total_cost"] == "-25.00"


def test_invalid_comparisons_rejected(client):
    good = {"name": "Bank", "fee": "0", "rate": "0.36"}
    assert compare(client, []).status_code == 422
    assert compare(client, [good] * 11).status_code == 422
    assert compare(client, [{**good, "fee": "3750"}]).status_code == 422
    assert compare(client, [{**good, "rate": "0"}]).status_code == 422
    assert compare(client, [good], to_currency="SAR").status_code == 422
