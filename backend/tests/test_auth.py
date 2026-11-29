from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import create_admin
from app.clock import utcnow
from app.config import DEFAULT_SECRET, DEMO_ADMIN, DEMO_STUDENT, settings
from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import User

from .conftest import PASSWORD, auth


def register(client, email="new@example.com", name="Ravi", password=PASSWORD):
    return client.post("/api/auth/register", json={"name": name, "email": email, "password": password})


def do_login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_register_creates_a_student_and_signs_in(client):
    r = register(client, email="  Ravi.Kumar@Example.COM ".strip())
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "ravi.kumar@example.com" and body["user"]["role"] == "student" and body["user"]["name"] == "Ravi"
    assert client.get("/api/auth/me", headers=auth(body["token"])).json()["email"] == "ravi.kumar@example.com"


def test_register_cannot_choose_a_role(client):
    r = client.post("/api/auth/register", json={"name": "Sneaky", "email": "sneaky@example.com", "password": PASSWORD, "role": "admin"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "student"


def test_duplicate_email_is_rejected_case_insensitively(client):
    assert register(client, email="dup@example.com").status_code == 201
    assert register(client, email="DUP@example.com").status_code == 409
    assert register(client, email=DEMO_ADMIN[0]).status_code == 409


@pytest.mark.parametrize("password,fragment", [("short1", "at least 8"), ("onlyletters", "letter and one number"), ("12345678", "letter and one number"), ("x" * 129 + "1", "at most 128")])
def test_password_policy(client, password, fragment):
    r = register(client, password=password)
    assert r.status_code == 422 and fragment in r.json()["detail"][0]["msg"]


def test_register_validation(client):
    assert register(client, email="not-an-email").status_code == 422
    assert register(client, name="   ").status_code == 422
    assert client.post("/api/auth/register", json={"email": "a@example.com", "password": PASSWORD}).status_code == 422


def test_login_success_is_case_insensitive_on_email(client):
    register(client, email="mixed@example.com")
    r = do_login(client, "MIXED@Example.com", PASSWORD)
    assert r.status_code == 200 and r.json()["user"]["email"] == "mixed@example.com"


def test_wrong_password_and_unknown_email_look_identical(client):
    register(client, email="real@example.com")
    wrong = do_login(client, "real@example.com", "Wrong-pass1")
    unknown = do_login(client, "nobody@example.com", "Wrong-pass1")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Incorrect email or password."}


def test_lockout_after_repeated_failures(client):
    register(client, email="lock@example.com")
    for _ in range(settings.max_failed_logins):
        assert do_login(client, "lock@example.com", "Wrong-pass1").status_code == 401
    locked = do_login(client, "lock@example.com", PASSWORD)  # even the right password is refused while locked
    assert locked.status_code == 429 and "Try again in" in locked.json()["detail"]

    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == "lock@example.com"))
        u.locked_until = utcnow() - timedelta(seconds=1)
        db.commit()
    assert do_login(client, "lock@example.com", PASSWORD).status_code == 200


def test_successful_login_resets_the_failure_counter(client):
    register(client, email="reset@example.com")
    for _ in range(settings.max_failed_logins - 1):
        do_login(client, "reset@example.com", "Wrong-pass1")
    assert do_login(client, "reset@example.com", PASSWORD).status_code == 200
    for _ in range(settings.max_failed_logins - 1):  # would lock if the counter had not reset
        assert do_login(client, "reset@example.com", "Wrong-pass1").status_code == 401
    assert do_login(client, "reset@example.com", PASSWORD).status_code == 200


def test_me_requires_a_valid_token(client, signup):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    headers, _ = signup(name="Meena")
    assert client.get("/api/auth/me", headers=headers).json()["name"] == "Meena"


def test_forged_and_expired_tokens_are_rejected(client, signup):
    _, user = signup()
    good = dict(sub=str(user["id"]), tv=0)
    forged = jwt.encode({**good, "exp": utcnow() + timedelta(days=1)}, "wrong-secret-wrong-secret-wrong-secret-1", algorithm="HS256")
    old = jwt.encode({**good, "exp": utcnow() - timedelta(minutes=1)}, settings.jwt_secret, algorithm="HS256")
    no_version = jwt.encode({"sub": str(user["id"]), "exp": utcnow() + timedelta(days=1)}, settings.jwt_secret, algorithm="HS256")
    for t in (forged, old, no_version):
        assert client.get("/api/auth/me", headers=auth(t)).status_code == 401


def test_role_comes_from_the_database_not_the_token(client, signup):
    headers, user = signup()
    claim = jwt.encode({"sub": str(user["id"]), "tv": 0, "role": "admin", "exp": utcnow() + timedelta(days=1)}, settings.jwt_secret, algorithm="HS256")
    assert client.get("/api/admin/stats", headers=auth(claim)).status_code == 403


def test_inactive_account_cannot_sign_in(client, signup, admin):
    _, user = signup(email="gone@example.com")
    assert client.patch(f"/api/admin/users/{user['id']}", json={"is_active": False}, headers=admin).status_code == 200
    assert do_login(client, "gone@example.com", PASSWORD).status_code == 403
    assert do_login(client, "gone@example.com", "Wrong-pass1").status_code == 401  # no hint about the account to a wrong guess


def test_change_password(client, signup):
    headers, user = signup(email="chg@example.com")
    url = "/api/auth/change-password"
    assert client.post(url, headers=headers, json={"current_password": "Nope-12345", "new_password": "Brand-new-1"}).status_code == 400
    assert client.post(url, headers=headers, json={"current_password": PASSWORD, "new_password": PASSWORD}).status_code == 400
    assert client.post(url, headers=headers, json={"current_password": PASSWORD, "new_password": "short"}).status_code == 422
    assert client.post(url).status_code == 401

    r = client.post(url, headers=headers, json={"current_password": PASSWORD, "new_password": "Brand-new-1"})
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401              # old token is dead everywhere
    assert client.get("/api/auth/me", headers=auth(r.json()["token"])).status_code == 200  # the fresh one works
    assert do_login(client, "chg@example.com", PASSWORD).status_code == 401
    assert do_login(client, "chg@example.com", "Brand-new-1").status_code == 200


def test_demo_accounts_exist_with_hashed_passwords(client, login):
    headers, admin_user = login(*DEMO_ADMIN[:2])
    _, student_user = login(*DEMO_STUDENT[:2])
    assert admin_user["role"] == "admin" and student_user["role"] == "student"
    with SessionLocal() as db:
        for email, password, _ in (DEMO_ADMIN, DEMO_STUDENT):
            h = db.scalar(select(User.password_hash).where(User.email == email))
            assert h.startswith("scrypt$") and password not in h
    assert client.get("/api/admin/stats", headers=headers).status_code == 200


def test_password_hashes_are_salted(client):
    register(client, email="a1@example.com")
    register(client, email="a2@example.com")
    with SessionLocal() as db:
        h = db.scalars(select(User.password_hash).where(User.email.in_(["a1@example.com", "a2@example.com"]))).all()
    assert h[0] != h[1]


# ---------- production safety ----------
def _fresh_start(monkeypatch, **overrides):
    Base.metadata.drop_all(engine)
    for k, v in overrides.items():
        monkeypatch.setattr(settings, k, v)
    return TestClient(app)


def test_production_refuses_default_or_short_secret(monkeypatch):
    for secret in (DEFAULT_SECRET, "too-short"):
        with pytest.raises(RuntimeError, match="GW_JWT_SECRET"):
            with _fresh_start(monkeypatch, env="production", jwt_secret=secret, seed_demo_accounts=False):
                pass


def test_production_refuses_demo_accounts(monkeypatch):
    with pytest.raises(RuntimeError, match="Demo accounts"):
        with _fresh_start(monkeypatch, env="production", jwt_secret="p" * 40, seed_demo_accounts=True):
            pass


def test_production_starts_without_demo_accounts(monkeypatch):
    with _fresh_start(monkeypatch, env="production", jwt_secret="p" * 40) as c:  # seed_demo_accounts unset -> off in production
        assert c.get("/api/health").status_code == 200
        assert do_login(c, *DEMO_ADMIN[:2]).status_code == 401
        assert do_login(c, *DEMO_STUDENT[:2]).status_code == 401


# ---------- create_admin command ----------
def test_create_admin_command(client, monkeypatch, capsys):
    monkeypatch.setenv("GW_ADMIN_PASSWORD", "Owner-pass-1")
    assert create_admin.main(["--email", "Owner@School.in", "--name", "Owner"]) == 0
    r = do_login(client, "owner@school.in", "Owner-pass-1")
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    assert client.get("/api/admin/stats", headers=auth(r.json()["token"])).status_code == 200


def test_create_admin_rejects_weak_password(client, monkeypatch, capsys):
    monkeypatch.setenv("GW_ADMIN_PASSWORD", "weak")
    assert create_admin.main(["--email", "weak@school.in", "--name", "Weak"]) == 1
    assert "at least 8" in capsys.readouterr().err
    assert do_login(client, "weak@school.in", "weak").status_code == 401


def test_create_admin_promotes_an_existing_student_and_resets_the_password(client, monkeypatch):
    register(client, email="teacher@school.in", password="Old-pass-123")
    monkeypatch.setenv("GW_ADMIN_PASSWORD", "New-pass-123")
    assert create_admin.main(["--email", "teacher@school.in", "--name", "Teacher"]) == 0
    assert do_login(client, "teacher@school.in", "Old-pass-123").status_code == 401
    assert do_login(client, "teacher@school.in", "New-pass-123").json()["user"]["role"] == "admin"
