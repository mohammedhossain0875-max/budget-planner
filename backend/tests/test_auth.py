from sqlalchemy import select

from app.models import User
from tests.conftest import signup


def test_register_and_me(client):
    headers = signup(client, email="Faris@Example.com")
    me = client.get("/auth/me", headers=headers).json()
    assert me["email"] == "faris@example.com"  # stored lowercase
    assert me["home_currency"] == "SAR"
    assert me["local_currency"] == "CAD"


def test_user_can_pick_currencies(client):
    headers = signup(client, home_currency="inr", local_currency="cad")
    assert client.get("/auth/me", headers=headers).json()["home_currency"] == "INR"


def test_password_is_hashed_not_stored(client, db):
    signup(client, password="correct-horse-1")
    user = db.scalar(select(User))
    assert "correct-horse-1" not in user.password_hash
    assert user.password_hash.startswith("$argon2")


def test_duplicate_email_rejected(client):
    signup(client)
    response = client.post("/auth/register", json={"email": "FARIS@example.com", "password": "another-pass"})
    assert response.status_code == 409


def test_wrong_password_and_unknown_email_look_the_same(client):
    signup(client)
    wrong_pw = client.post("/auth/login", data={"username": "faris@example.com", "password": "nope-nope"})
    no_user = client.post("/auth/login", data={"username": "ghost@example.com", "password": "nope-nope"})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()


def test_bad_signup_input_rejected(client):
    assert client.post("/auth/register", json={"email": "not-an-email", "password": "long-enough"}).status_code == 422
    assert client.post("/auth/register", json={"email": "a@example.com", "password": "short"}).status_code == 422
    assert client.post(
        "/auth/register", json={"email": "a@example.com", "password": "long-enough", "home_currency": "JPY"}
    ).status_code == 422


def test_protected_routes_need_a_valid_token(client):
    assert client.get("/accounts").status_code == 401
    assert client.get("/accounts", headers={"Authorization": "Bearer garbage"}).status_code == 401
