import json
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).parents[1]
SITE_PASSWORD = "the site password"
SIGNUP_CODE = "a-long-sign-up-code"
PASSWORD = "correct horse battery staple"

# Tests use their own database next to the development one, and never the real one.
base = make_url(dotenv_values(BACKEND / ".env.example")["DATABASE_URL"])
TEST_DATABASE = "study_buddy_test"
os.environ["DATABASE_URL"] = base.set(database=TEST_DATABASE).render_as_string(hide_password=False)
for name in ("DATABASE_URL_UNPOOLED", "VERCEL"):
    os.environ.pop(name, None)


@pytest.fixture(scope="session")
def database():
    admin = create_engine(base.set(drivername="postgresql+psycopg"), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"drop database if exists {TEST_DATABASE} with (force)"))
        connection.execute(text(f"create database {TEST_DATABASE}"))
    admin.dispose()
    command.upgrade(Config(BACKEND / "alembic.ini"), "head")


@pytest.fixture
def db(database):
    from app.database import engine

    with engine().begin() as connection:
        connection.execute(text("delete from login_attempts"))
        connection.execute(text("delete from collections"))
        connection.execute(text("delete from users where not is_owner"))
        connection.execute(text("update users set username = null, password_hash = null, reset_hash = null"))
    return engine()


@pytest.fixture(autouse=True)
def secrets(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", SITE_PASSWORD)
    monkeypatch.setenv("SIGNUP_CODE", SIGNUP_CODE)
    # Real passwords are slow to check on purpose.
    monkeypatch.setattr("app.services.passwords.COST", 2)
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)


@pytest.fixture
def visitor():
    """Someone who has not logged in."""
    from app.main import app

    return TestClient(app)


@pytest.fixture
def client(visitor, db):
    """The owner, logged in."""
    body = {"sitePassword": SITE_PASSWORD, "username": "matt", "password": PASSWORD}
    response = visitor.post("/api/setup", json=body)
    assert response.status_code == 204, response.text
    return visitor


@pytest.fixture
def other(client):
    """Someone else, who signed up."""
    from app.main import app

    friend = TestClient(app)
    response = friend.post("/api/signup", json={"code": SIGNUP_CODE, "username": "sam", "password": PASSWORD})
    assert response.status_code == 204, response.text
    return friend


@pytest.fixture
def import_file(client):
    """Imports a file the way the app does: check it, then confirm."""

    def run(content, **options):
        body = {"content": content if isinstance(content, str) else json.dumps(content), **options}
        preview = client.post("/api/imports/preview", json=body)
        assert preview.status_code == 200, preview.json()
        done = client.post("/api/imports", json={**body, "fingerprint": preview.json()["fingerprint"]})
        assert done.status_code == 204, done.json()
        return preview.json()

    return run


@pytest.fixture
def german(import_file):
    return import_file((BACKEND / "examples/german-basics.json").read_text(encoding="utf-8"))
