from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from starlette.requests import Request

from app.main import OPEN_PATHS, app
from app.services import auth, passwords
from app.settings import StudySettings
from tests.conftest import BACKEND, PASSWORD, SIGNUP_CODE, SITE_PASSWORD

NEW_PASSWORD = "another good password"


def log_in(visitor, username="matt", password=PASSWORD):
    return visitor.post("/api/login", json={"username": username, "password": password})


def sign_up(visitor, username="sam", password=PASSWORD, code=SIGNUP_CODE):
    return visitor.post("/api/signup", json={"code": code, "username": username, "password": password})


def set_up(visitor, username="matt", password=PASSWORD, site_password=SITE_PASSWORD):
    body = {"sitePassword": site_password, "username": username, "password": password}
    return visitor.post("/api/setup", json=body)


def logged_in(visitor):
    response = visitor.get("/api/account")
    return response.json()["username"] if response.status_code == 200 else None


def person(client, username="sam"):
    return next(p["id"] for p in client.get("/api/people").json()["people"] if p["username"] == username)


@pytest.fixture
def fresh():
    """Another device."""
    return TestClient(app)


def every_route():
    return [(method.upper(), path) for path, methods in app.openapi()["paths"].items() for method in methods]


def test_every_route_is_locked_unless_listed(visitor):
    routes = {(m, p) for m, p in every_route() if p not in OPEN_PATHS}
    assert {("GET", "/api/collections"), ("GET", "/api/people"), ("POST", "/api/account/delete")} <= routes
    for method, path in [*routes, ("GET", "/api/docs"), ("GET", "/api/openapi.json"), ("GET", "/api/nope")]:
        assert visitor.request(method, path, json={}).status_code == 401, path


def test_log_in_and_out(client, fresh):
    response = log_in(fresh, " Matt ")
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Max-Age=7776000" in cookie
    assert logged_in(fresh) == "matt"
    assert fresh.post("/api/logout").status_code == 204
    assert logged_in(fresh) is None


def test_cookie_is_secure_on_vercel(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    assert "Secure" in log_in(client).headers["set-cookie"]


@pytest.mark.parametrize(
    ("username", "password"), [("matt", ""), ("matt", PASSWORD + " "), ("matt", "pässword"), ("nobody", PASSWORD), ("", ""), ("a\0bc", PASSWORD)]
)
def test_wrong_login(client, fresh, username, password):
    response = log_in(fresh, username, password)
    assert (response.status_code, response.json()["detail"]) == (403, "That username or password is not right")
    assert "set-cookie" not in response.headers


def test_nobody_can_log_in_before_setup(visitor, db):
    assert visitor.get("/api/access").json() == {"needsSetup": True, "signUpOpen": True}
    for username in ("", "matt", "None"):
        assert log_in(visitor, username, "").status_code == 403


def test_waits_after_five_wrong_tries(client, fresh, db):
    wrong = [log_in(fresh, "matt", "wrong"), sign_up(fresh, code="wrong"), set_up(fresh, site_password="wrong")]
    wrong += [log_in(fresh, "nobody", "wrong"), client.post("/api/account/delete", json={"password": "x"})]
    assert [r.status_code for r in wrong[:4]] == [403] * 4
    # The owner cannot be deleted, so that did not count as a try.
    assert log_in(fresh).status_code == 204
    # Logging in did not clear the count either.
    assert log_in(fresh, "matt", "wrong").status_code == 403
    assert [r.status_code for r in (log_in(fresh), sign_up(fresh), set_up(fresh))] == [429] * 3
    with db.begin() as connection:
        connection.execute(text("update login_attempts set created_at = now() - interval '16 minutes'"))
    assert log_in(fresh).status_code == 204


def test_a_burst_cannot_get_past_the_limit(client):
    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(lambda _: log_in(client, "matt", "wrong").status_code, range(12)))
    assert codes.count(403) == 5


def test_setup_keeps_what_the_first_user_had(visitor, db, fresh):
    with db.begin() as connection:
        connection.execute(text("insert into collections (user_id, key, name, description, lang) select id, 'old', 'Old', '', 'en' from users"))
    assert set_up(visitor).status_code == 204
    assert [c["key"] for c in visitor.get("/api/collections").json()] == ["old"]
    assert visitor.get("/api/access").json()["needsSetup"] is False
    # Forgotten logins are fixed the same way, which logs out the other devices.
    assert set_up(fresh, "matthew", NEW_PASSWORD).status_code == 204
    assert [c["key"] for c in fresh.get("/api/collections").json()] == ["old"]
    assert logged_in(visitor) is None


def test_sign_up(client, fresh):
    assert sign_up(fresh, " Sam_1 ").status_code == 204
    assert fresh.get("/api/account").json() | {"id": ""} == {"id": "", "username": "sam_1", "isOwner": False}
    assert fresh.get("/api/collections").json() == []
    response = sign_up(TestClient(app), "SAM_1")
    assert (response.status_code, response.json()["detail"]) == (409, "That username is taken")


@pytest.mark.parametrize("username", ["", "ab", "a" * 31, "two words", "-sam", "säm", "sam!", "sam\n"[:3] + "\0"])
def test_bad_usernames(client, fresh, username):
    assert sign_up(fresh, username).status_code == 400


@pytest.mark.parametrize("password", ["", "short", "aaaaaaaaaaaa", "samsamsamsam", "x" * 100 + "abcdef" * 20])
def test_bad_passwords(client, fresh, password):
    assert sign_up(fresh, "samsamsamsam", password).status_code == 400
    assert logged_in(fresh) is None


def test_sign_ups_can_be_closed(client, fresh, monkeypatch):
    for code, status in ((None, 403), ("short", 503)):
        monkeypatch.setenv("SIGNUP_CODE", code) if code else monkeypatch.delenv("SIGNUP_CODE")
        assert sign_up(fresh, code=code or "").status_code == status
        assert fresh.get("/api/access").json()["signUpOpen"] is False
        assert client.get("/api/people").json()["signUpCode"] is None
    # Everyone who already has an account can still get in.
    assert log_in(fresh).status_code == 204


def test_there_is_a_most_people(client, fresh, monkeypatch):
    monkeypatch.setattr(auth, "study_settings", lambda: StudySettings(max_users=2))
    assert sign_up(fresh, "sam").status_code == 204
    assert sign_up(fresh, "alex").status_code == 403


def test_two_people_cannot_take_one_name(client):
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda _: sign_up(TestClient(app)).status_code, range(6)))
    assert sorted(codes) == [204] + [409] * 5


def test_changing_the_password(client, other, fresh):
    log_in(fresh, "sam")
    change = lambda current, new: other.post("/api/account/password", json={"current": current, "password": new})  # noqa: E731
    assert change("wrong", NEW_PASSWORD).status_code == 403
    assert change(PASSWORD, "short").status_code == 400
    assert logged_in(fresh) == "sam"
    assert change(PASSWORD, NEW_PASSWORD).status_code == 204
    assert (logged_in(other), logged_in(fresh), logged_in(client)) == ("sam", None, "matt")
    assert (log_in(fresh, "sam").status_code, log_in(fresh, "sam", NEW_PASSWORD).status_code) == (403, 204)


def test_logging_out_other_devices(client, other, fresh):
    log_in(fresh, "sam")
    assert other.post("/api/account/log-out-others").status_code == 204
    assert (logged_in(other), logged_in(fresh), logged_in(client)) == ("sam", None, "matt")


def test_deleting_an_account(client, other, db, import_file):
    import_file({"version": 1, "key": "c", "name": "C", "items": []})
    assert other.post("/api/account/delete", json={"password": "wrong"}).status_code == 403
    assert other.post("/api/account/delete", json={"password": PASSWORD}).status_code == 204
    assert logged_in(other) is None
    assert log_in(other, "sam").status_code == 403
    assert client.post("/api/account/delete", json={"password": PASSWORD}).status_code == 403
    assert len(client.get("/api/collections").json()) == 1


def test_choosing_a_new_password_with_a_link(client, other, fresh, db):
    token = client.post(f"/api/people/{person(client)}/reset").json()["token"]
    with db.connect() as connection:
        assert token not in str(connection.execute(text("select * from users")).all())
    use = lambda password: fresh.post("/api/reset", json={"token": token, "password": password})  # noqa: E731
    assert logged_in(other) == "sam"
    assert use("short").status_code == 400
    assert use(NEW_PASSWORD).status_code == 204
    assert (logged_in(fresh), logged_in(other)) == ("sam", None)
    assert use(NEW_PASSWORD).status_code == 403
    token = client.post(f"/api/people/{person(client)}/reset").json()["token"]
    with db.begin() as connection:
        connection.execute(text("update users set reset_expires = now() - interval '1 second'"))
    assert use(NEW_PASSWORD).status_code == 403


def test_removing_someone(client, other):
    assert client.delete(f"/api/people/{person(client)}").status_code == 204
    assert logged_in(other) is None
    for who in (person(client, "matt"), str(uuid4())):
        assert client.delete(f"/api/people/{who}").status_code == 404
        assert client.post(f"/api/people/{who}/reset").status_code == 404


def test_only_the_owner_manages_people(client, other):
    owner = person(client, "matt")
    assert [
        other.get("/api/people").status_code,
        other.post(f"/api/people/{owner}/reset").status_code,
        other.delete(f"/api/people/{owner}").status_code,
    ] == [403] * 3
    people = client.get("/api/people").json()
    assert [p["username"] for p in people["people"]] == ["matt", "sam"]
    assert (people["signUpCode"], people["maxUsers"]) == (SIGNUP_CODE, 20)


def test_cookie_expires(client, monkeypatch):
    monkeypatch.setattr(auth, "COOKIE_LIFETIME", -auth.COOKIE_LIFETIME)
    assert logged_in(client) is None


def test_cookies_that_do_not_count(client, fresh, monkeypatch):
    # The third is how cookies were made when there was one password.
    old = auth.URLSafeTimedSerializer("s" * 32, salt="session").dumps(client.get("/api/account").json()["id"])
    for value in ("made.up.cookie", auth.signer().dumps("x"), old, auth.signer().dumps([str(uuid4()), 1])):
        fresh.cookies.clear()
        fresh.cookies.set(auth.COOKIE, value)
        assert logged_in(fresh) is None
    monkeypatch.setenv("SESSION_SECRET", "t" * 32)
    assert logged_in(client) is None


def test_missing_secrets(client, fresh, monkeypatch):
    monkeypatch.delenv("APP_PASSWORD")
    assert set_up(fresh).status_code == 503
    assert log_in(fresh).status_code == 204  # Only needed for the owner's setup.
    monkeypatch.setenv("SESSION_SECRET", "short")
    assert logged_in(client) is None
    assert "SESSION_SECRET" in log_in(fresh).json()["detail"]


def test_passwords_are_scrambled(monkeypatch):
    monkeypatch.undo()
    first, second = passwords.hash_password("Straße 12345"), passwords.hash_password("Straße 12345")
    assert first != second and "Stra" not in first and first.startswith("scrypt$32768$8$3$")
    assert passwords.matches("Stra\u00dfe 12345", first)
    assert not passwords.matches("Straße 12346", first)
    assert not passwords.matches("", None)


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
