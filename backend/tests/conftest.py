import os
from collections.abc import Iterator
from datetime import date

import pytest

# Set before the app is imported. The test database is wiped between tests, so its name must say "test".
os.environ["FI_DATABASE_URL"] = os.environ.get("FI_TEST_DATABASE_URL", "postgresql+psycopg://fi:fi_dev@localhost:5432/fi_test")
os.environ["FI_AI_API_KEY"] = ""
os.environ["FI_SCHEDULER_ENABLED"] = "false"
assert "test" in os.environ["FI_DATABASE_URL"].rsplit("/", 1)[1]

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import Base, SessionLocal, engine
from app.deps import get_today
from app.main import app

TODAY = date(2027, 1, 20)
HEADERS = {"x-requested-with": "fi"}


@pytest.fixture(scope="session", autouse=True)
def schema() -> None:
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean(schema: None) -> Iterator[None]:
    names = ", ".join(f'"{t.schema}"."{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as c:
        c.execute(text(f"truncate {names} restart identity cascade"))
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def db() -> Iterator:
    with SessionLocal() as s:
        yield s


def make_client(email: str = "a@example.com") -> TestClient:
    c = TestClient(app, headers=HEADERS)
    r = c.post("/api/auth/register", json={"email": email, "password": "correct horse 9"})
    assert r.status_code == 201, r.text
    return c


@pytest.fixture
def api() -> TestClient:
    return make_client()


@pytest.fixture
def account(api: TestClient) -> int:
    return api.post("/api/accounts", json={"name": "Main", "opening_date": "2026-01-01", "opening_balance": 1000}).json()["id"]


def cats(api: TestClient) -> dict[str, int]:
    return {c["key"]: c["id"] for c in api.get("/api/categories").json()}


@pytest.fixture
def history(api: TestClient, account: int) -> dict[str, int]:
    """Twelve plain months: 2000 in, 700 rent, 300 groceries (3 x 100), 13.49 then 14.99 Netflix, so every expected value is easy to check by hand."""
    k = cats(api)

    def add(d: str, amount: float, name: str, cat: str) -> None:
        r = api.post("/api/transactions", json={"account_id": account, "date": d, "amount": amount, "description": name, "merchant": name, "category_id": k[cat]})
        assert r.status_code == 201, r.text
    for m in range(1, 13):
        p = f"2026-{m:02d}"
        add(f"{p}-01", 2000, "Employer", "salary")
        add(f"{p}-03", -700, "Landlord", "rent")
        for d in (6, 15, 24):
            add(f"{p}-{d:02d}", -100, "Market", "groceries")
        add(f"{p}-09", -13.49 if m < 9 else -14.99, "Netflix", "subscriptions")
    return k
