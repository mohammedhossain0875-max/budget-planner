"""Shared test setup: an in-memory database and fake exchange rates (no internet needed)."""

import os

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")

from datetime import date  # noqa: E402
from decimal import Decimal  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi import Depends  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import Base, get_db  # noqa: E402
from app.deps import get_mailer, get_rate_service  # noqa: E402
from app.main import app  # noqa: E402
from app.rates import RateService  # noqa: E402

TODAY = date(2026, 11, 12)

# Fake "CAD per 1 USD" history. With SAR fixed at 3.75 per USD:
#   2026-11-12: 1 CAD = 3.75 / 1.40 = 2.678571... SAR
#   2026-10-01: 1 CAD = 3.75 / 1.25 = 3.00 SAR
FAKE_CAD_PER_USD = {
    date(2026, 10, 1): Decimal("1.25"),
    date(2026, 11, 12): Decimal("1.40"),
}


class FakeFetcher:
    """Pretends to be the Frankfurter API. Records every call so tests can check caching."""

    def __init__(self):
        self.calls: list[tuple[str, date | None]] = []
        self.offline = False
        self.range_calls: list[tuple[str, date, date]] = []
        self.range_rates: dict[date, Decimal] = {}

    def __call__(self, currency: str, on_date: date | None):
        self.calls.append((currency, on_date))
        if self.offline:
            raise httpx.ConnectError("pretend the internet is down")
        if currency != "CAD":
            raise KeyError(currency)
        wanted = on_date or TODAY
        # Like the real API: no rate that day (weekend) -> last earlier working day.
        earlier = [d for d in FAKE_CAD_PER_USD if d <= wanted]
        if not earlier:
            raise KeyError(wanted)
        actual = max(earlier)
        return actual, FAKE_CAD_PER_USD[actual]

    def range(self, currency: str, start: date, end: date):
        """The API's date-range endpoint: one rate per working day."""
        self.range_calls.append((currency, start, end))
        if self.offline:
            raise httpx.ConnectError("pretend the internet is down")
        return {day: rate for day, rate in self.range_rates.items() if start <= day <= end}


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://",  # in memory: a fresh, empty database for every test
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def fetcher():
    return FakeFetcher()


@pytest.fixture
def rate_service(db, fetcher):
    return RateService(db, fetcher=fetcher, today=lambda: TODAY, range_fetcher=fetcher.range)


@pytest.fixture
def emails():
    """Every email the app "sent": (to, subject, text)."""
    return []


@pytest.fixture
def client(session_factory, fetcher, emails):
    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    def override_rates(db=Depends(get_db)):
        return RateService(db, fetcher=fetcher, today=lambda: TODAY, range_fetcher=fetcher.range)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_rate_service] = override_rates
    app.dependency_overrides[get_mailer] = lambda: lambda *email: emails.append(email)
    # Not used as `with TestClient(...)`, so startup doesn't create a real budget.db file.
    yield TestClient(app)
    app.dependency_overrides.clear()


def signup(client: TestClient, email: str = "faris@example.com", password: str = "correct-horse-1", **extra) -> dict:
    """Register + log in, and return the Authorization header for later requests."""
    response = client.post("/auth/register", json={"email": email, "password": password, **extra})
    assert response.status_code == 201, response.text
    response = client.post("/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
