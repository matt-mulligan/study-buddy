"""Nobody can see or change anything of someone else's."""

import json
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.main import OPEN_PATHS
from tests.test_auth import every_route

CARDS = {"version": 1, "key": "cards", "name": "Secret cards", "items": [{"key": "one", "values": {"front": "Hidden", "back": "1"}}]}


def attempt(**changes):
    return {"id": str(uuid4()), "collection": "cards", "question": "one:card", "marks": ["right"], **changes}


@pytest.fixture
def mine(client, import_file):
    import_file(CARDS)
    body = attempt()
    assert client.post("/api/attempts", json=body).status_code == 204
    return body


def everything(db):
    tables = ("collections", "items", "item_types", "templates", "progress", "attempts", "users")
    with db.connect() as connection:
        return {t: connection.execute(text(f"select * from {t} order by id")).all() for t in tables}


def test_every_route_with_someone_elses_things(client, other, mine, db):
    before = everything(db)
    people = client.get("/api/people").json()["people"]
    fill = {"{key}": "cards", "{attempt_id}": mine["id"], "{person_id}": people[0]["id"]}
    skip = {"/api/account/log-out-others"}  # Only ever about the person asking.
    for method, path in every_route():
        if path in OPEN_PATHS | skip:
            continue
        for name, value in fill.items():
            path = path.replace(name, value)
        assert "{" not in path
        response = other.request(method, path, json=attempt() if method == "POST" else None)
        assert "Secret" not in response.text and "Hidden" not in response.text, path
    assert everything(db) == before


def test_the_same_key_gives_each_their_own(client, other, mine, db):
    assert other.get("/api/collections/cards/session").status_code == 404
    assert other.get("/api/instructions", params={"collection": "cards"}).status_code == 404
    body = {"content": json.dumps({**CARDS, "name": "Theirs"})}
    preview = other.post("/api/imports/preview", json=body).json()
    assert preview["isNew"]
    assert other.post("/api/imports", json={**body, "fingerprint": preview["fingerprint"]}).status_code == 204
    assert [c["name"] for c in client.get("/api/collections").json()] == ["Secret cards"]
    # My answer does not count for them.
    assert other.get("/api/collections").json()[0]["waiting"]["new"] == 1
    assert other.delete("/api/collections/cards").status_code == 204
    assert client.get("/api/collections").json()[0]["waiting"] == {"due": 0, "new": 0, "nextDueInDays": 2}


def test_answers_are_not_saved_to_whoever_is_logged_in(client, other, mine, db):
    me = client.get("/api/account").json()["id"]
    before = everything(db)
    assert other.post("/api/attempts", json=attempt(user=me)).status_code == 401
    assert other.delete(f"/api/attempts/{mine['id']}", params={"user": me}).status_code == 401
    assert everything(db) == before
    assert client.delete(f"/api/attempts/{mine['id']}", params={"user": me}).status_code == 204


def test_removing_someone_removes_only_their_things(client, other, mine, db):
    before = everything(db)
    body = {"content": json.dumps(CARDS)}
    fingerprint = other.post("/api/imports/preview", json=body).json()["fingerprint"]
    other.post("/api/imports", json={**body, "fingerprint": fingerprint})
    other.post("/api/attempts", json=attempt())
    people = client.get("/api/people").json()["people"]
    assert client.delete(f"/api/people/{people[1]['id']}").status_code == 204
    after = everything(db)
    assert {t: len(rows) for t, rows in after.items()} == {t: len(rows) - (t == "users") for t, rows in before.items()}
