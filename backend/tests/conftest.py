import itertools
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="gw-test-")
os.environ["GW_DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["GW_FRONTEND_DIST"] = f"{_tmp}/no-dist"
os.environ["GW_ENV"] = "dev"
os.environ["GW_JWT_SECRET"] = "test-secret-test-secret-test-secret-123"
os.environ["GW_PASSWORD_COST"] = "10"  # fast scrypt for tests; production default is 14

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import DEMO_ADMIN, DEMO_STUDENT  # noqa: E402
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

_emails = itertools.count(1)
PASSWORD = "Passw0rd!"


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:  # runs lifespan: create tables, seed content and demo accounts
        yield c


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def login(client):
    def _login(email, password):
        r = client.post("/api/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return auth(r.json()["token"]), r.json()["user"]
    return _login


@pytest.fixture
def signup(client):
    """Registers a new student. Returns (headers, user)."""
    def _signup(name="Asha Kumari", email=None, password=PASSWORD):
        email = email or f"student{next(_emails)}@example.com"
        r = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
        assert r.status_code == 201, r.text
        return auth(r.json()["token"]), r.json()["user"]
    return _signup


@pytest.fixture
def admin(login):
    return login(DEMO_ADMIN[0], DEMO_ADMIN[1])[0]


@pytest.fixture
def demo_student(login):
    return login(DEMO_STUDENT[0], DEMO_STUDENT[1])
