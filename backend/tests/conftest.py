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
    return engine()


@pytest.fixture(autouse=True)
def secrets(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", PASSWORD)
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)


@pytest.fixture
def visitor():
    """Someone who has not logged in."""
    from app.main import app

    return TestClient(app)


@pytest.fixture
def client(visitor, db):
    """Someone who has."""
    assert visitor.post("/api/login", json={"password": PASSWORD}).status_code == 204
    return visitor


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
