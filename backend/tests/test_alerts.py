from decimal import Decimal

import pytest

from app.check_alerts import check_alerts
from tests import conftest
from tests.conftest import TODAY, signup

# "Today": 1 CAD = 3.75 / 1.40 = 2.6786 SAR, and 1 SAR = 0.3733 CAD.


def add_alert(client, headers, target, from_currency="SAR", to_currency="CAD"):
    return client.post("/alerts", headers=headers, json={
        "from_currency": from_currency, "to_currency": to_currency, "target_rate": target,
    })


def alerts(client, headers):
    return client.get("/alerts", headers=headers).json()


@pytest.fixture
def move_rate(monkeypatch):
    def move(cad_per_usd):
        monkeypatch.setitem(conftest.FAKE_CAD_PER_USD, TODAY, Decimal(cad_per_usd))

    return move


@pytest.fixture
def run(db, rate_service, emails):
    return lambda send=lambda *email: emails.append(email): check_alerts(db, rate_service, send)


def test_direction_follows_from_the_current_rate(client):
    headers = signup(client)
    assert add_alert(client, headers, "0.39").json()["direction"] == "above"
    assert add_alert(client, headers, "0.350").json()["direction"] == "below"
    assert [a["target_rate"] for a in alerts(client, headers)] == ["0.35", "0.39"]


def test_sent_once_then_switched_off(client, run, emails, move_rate):
    headers = signup(client)
    add_alert(client, headers, "0.39")
    assert run() == (0, 0)
    move_rate("1.47")  # 1 SAR = 0.3920 CAD
    assert run() == (1, 0)
    assert run() == (0, 0)

    assert emails[0][0] == "faris@example.com"
    assert "1 SAR = 0.3920 CAD" in emails[0][1]
    alert = alerts(client, headers)[0]
    assert (alert["active"], alert["triggered_rate"]) == (False, "0.392000")
    assert alert["triggered_at"].endswith("Z")  # marked as UTC


def test_falling_rate(client, run, emails, move_rate):
    add_alert(client, signup(client), "0.35")
    move_rate("1.47")
    assert run() == (0, 0)  # rising doesn't count
    move_rate("1.30")
    assert run() == (1, 0)
    assert "fallen to" in emails[0][2]


def test_exactly_on_target_counts(client, run, move_rate):
    add_alert(client, signup(client), "0.40")
    move_rate("1.50")
    assert run() == (1, 0)


def test_failed_email_is_tried_again(client, run, emails, move_rate):
    def broken(*email):
        raise OSError("mail server is down")

    headers = signup(client)
    add_alert(client, headers, "0.39")
    move_rate("1.47")
    assert run(broken) == (0, 1)
    assert alerts(client, headers)[0]["active"] is True
    assert run() == (1, 0)


def test_no_rate_is_reported_and_keeps_the_alert(client, run, fetcher, session_factory):
    from app.models import ExchangeRate

    headers = signup(client)
    add_alert(client, headers, "0.39")
    with session_factory() as db:
        db.query(ExchangeRate).delete()
        db.commit()
    fetcher.offline = True
    assert run() == (0, 1)
    assert alerts(client, headers)[0]["active"] is True


def test_turning_it_back_on(client, run, move_rate):
    headers = signup(client)
    alert_id = add_alert(client, headers, "0.39").json()["id"]
    move_rate("1.47")
    run()
    again = lambda: client.post(f"/alerts/{alert_id}/reactivate", headers=headers)  # noqa: E731
    assert again().status_code == 409  # still past the target
    move_rate("1.40")
    assert again().json()["active"] is True
    move_rate("1.47")
    assert run() == (1, 0)


def test_invalid_alerts_rejected(client):
    headers = signup(client)
    assert add_alert(client, headers, "0").status_code == 422
    assert add_alert(client, headers, "1", to_currency="SAR").status_code == 422
    assert add_alert(client, headers, "1", to_currency="USD").status_code == 422  # pegged: never moves
    assert add_alert(client, headers, "0.373333").status_code == 422  # already there


def test_alert_limit(client):
    headers = signup(client)
    codes = [add_alert(client, headers, "0.39").status_code for _ in range(21)]
    assert codes == [201] * 20 + [422]


def test_alerts_are_private(client):
    mine = signup(client)
    alert_id = add_alert(client, mine, "0.39").json()["id"]
    other = signup(client, email="other@example.com")
    assert alerts(client, other) == []
    assert client.delete(f"/alerts/{alert_id}", headers=other).status_code == 404
    assert client.post(f"/alerts/{alert_id}/reactivate", headers=other).status_code == 404
    assert client.delete(f"/alerts/{alert_id}", headers=mine).status_code == 204
