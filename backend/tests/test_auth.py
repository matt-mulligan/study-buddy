from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from starlette.requests import Request

from app.main import OPEN_PATHS, app
from app.services import auth
from tests.conftest import BACKEND, PASSWORD


def log_in(visitor, password=PASSWORD):
    return visitor.post("/api/login", json={"password": password})


def test_every_route_is_locked_unless_listed(visitor):
    paths = {route.path for route in app.routes} - OPEN_PATHS
    assert {"/api/collections", "/api/docs", "/api/openapi.json"} <= paths
    for path in [*paths, "/api/nope"]:
        assert visitor.get(path.replace("{key}", "german-basics")).status_code == 401, path


def test_log_in_and_out(visitor, db):
    response = log_in(visitor)
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Max-Age=7776000" in cookie
    assert visitor.get("/api/collections").status_code == 200
    assert visitor.post("/api/logout").status_code == 204
    assert visitor.get("/api/collections").status_code == 401


def test_cookie_is_secure_on_vercel(visitor, db, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    assert "Secure" in log_in(visitor).headers["set-cookie"]


@pytest.mark.parametrize("password", ["", "wrong", PASSWORD + " ", "pässword"])
def test_wrong_password(visitor, db, password):
    response = log_in(visitor, password)
    assert response.status_code == 403
    assert "set-cookie" not in response.headers


def test_waits_after_five_wrong_tries(visitor, db):
    assert [log_in(visitor, "wrong").status_code for _ in range(6)] == [403] * 5 + [429]
    assert log_in(visitor).status_code == 429
    with db.begin() as connection:
        connection.execute(text("update login_attempts set created_at = now() - interval '16 minutes'"))
    assert log_in(visitor).status_code == 204


def test_a_burst_cannot_get_past_the_limit(visitor, db):
    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(lambda _: log_in(visitor, "wrong").status_code, range(12)))
    assert codes.count(403) == 5


def test_changing_the_password_logs_everyone_out(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "something else")
    assert client.get("/api/collections").status_code == 401


def test_cookie_expires(client, monkeypatch):
    monkeypatch.setattr(auth, "COOKIE_LIFETIME", -auth.COOKIE_LIFETIME)
    assert client.get("/api/collections").status_code == 401


def test_made_up_cookie(visitor):
    visitor.cookies.set(auth.COOKIE, "made.up.cookie")
    assert visitor.get("/api/collections").status_code == 401


@pytest.mark.parametrize(("name", "value"), [("APP_PASSWORD", ""), ("SESSION_SECRET", "short")])
def test_missing_secrets_lock_everything(client, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    assert client.get("/api/collections").status_code == 401
    response = log_in(client, value)
    assert response.status_code == 503
    assert name in response.json()["detail"]


def address(headers, host="10.0.0.1"):
    raw = [(k.encode(), v.encode()) for k, v in headers.items()]
    return auth.client_address(Request({"type": "http", "headers": raw, "client": (host, 1)}))


def test_client_address(monkeypatch):
    assert address({"x-real-ip": "1.2.3.4"}) == "10.0.0.1"
    monkeypatch.setenv("VERCEL", "1")
    assert address({"x-real-ip": "1.2.3.4"}) == "1.2.3.4"
    assert address({"x-real-ip": "2001:db8::1"}) == address({"x-real-ip": "2001:db8::2"})


def test_migrations_match_the_models(database):
    command.check(Config(BACKEND / "alembic.ini"))
