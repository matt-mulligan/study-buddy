import json
from datetime import UTC, datetime, timedelta
from functools import partial
from uuid import uuid4

import fsrs
import pytest
from sqlalchemy import text

from app.services import progress, scheduling

CARDS = {
    "version": 1,
    "key": "cards",
    "name": "Cards",
    "itemTypes": [
        {
            "key": "word",
            "name": "Word",
            "fields": [{"key": k, "label": k} for k in ("front", "back", "past")],
            "templates": [
                {"key": "card", "type": "flip", "prompt": "{{front}}", "answer": "back"},
                {"key": "parts", "type": "flip", "prompt": "{{front}}", "answer": ["back", "past"]},
            ],
        }
    ],
    "items": [
        {"key": "one", "section": "a", "values": {"front": "1", "back": "one"}},
        {"key": "two", "section": "a/b", "values": {"front": "2", "back": "two"}},
        {"key": "three", "values": {"front": "3", "back": "three", "past": "drei"}},
    ],
}


class Clock:
    now = datetime(2027, 1, 1, 9, tzinfo=UTC)

    def tomorrow(self):
        self.now += timedelta(days=1)


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(progress, "current_time", lambda: clock.now)
    monkeypatch.setattr(scheduling.fsrs, "Scheduler", partial(fsrs.Scheduler, enable_fuzzing=False))
    return clock


@pytest.fixture
def cards(import_file, clock):
    import_file(CARDS)


@pytest.fixture
def answer(client, cards):
    def send(question, *marks, status=204, **extra):
        body = {"id": str(uuid4()), "collection": "cards", "question": question, "marks": marks, **extra}
        response = client.post("/api/attempts", json=body)
        assert response.status_code == status, response.text
        return body

    return send


def session(client, **params):
    body = client.get("/api/collections/cards/session", params=params).json()
    return [q["id"] for q in body["questions"]], body["waiting"]


def home(client):
    return client.get("/api/collections").json()[0]


def saved(db, table, columns="*"):
    with db.connect() as connection:
        return [r._asdict() for r in connection.execute(text(f"select {columns} from {table} order by created_at"))]


def test_answers_move_questions_from_new_to_later_to_due(client, answer, clock):
    assert home(client)["waiting"] == {"due": 0, "new": 4, "nextDueInDays": None}
    answer("one:card", "wrong")
    answer("two:card", "right")
    assert home(client)["waiting"] == {"due": 0, "new": 2, "nextDueInDays": 1}
    section = home(client)["sections"][0]
    assert section["waiting"] == {"due": 0, "new": 0, "nextDueInDays": 1}
    assert section["children"][0]["waiting"] == {"due": 0, "new": 0, "nextDueInDays": 2}
    clock.tomorrow()
    assert home(client)["waiting"] == {"due": 1, "new": 2, "nextDueInDays": 1}


def test_session_gives_overdue_then_due_then_new(client, answer, clock):
    assert session(client, limit=2) == (["one:card", "two:card"], {"due": 0, "new": 2, "nextDueInDays": None})
    answer("three:card", "wrong")
    clock.tomorrow()
    answer("two:card", "wrong")
    clock.tomorrow()
    ids, waiting = session(client, limit=3)
    assert ids == ["three:card", "two:card", "one:card"]
    assert waiting == {"due": 0, "new": 1, "nextDueInDays": None}


def test_nothing_waiting_still_allows_practice(client, answer):
    for question in ("one:card", "two:card"):
        answer(question, "right")
    assert session(client, section="a") == ([], {"due": 0, "new": 0, "nextDueInDays": 2})
    ids, _ = session(client, section="a", practise=True)
    assert sorted(ids) == ["one:card", "two:card"]


def test_practice_is_saved_but_only_wrong_moves_the_date(client, answer, db):
    answer("one:card", "right")
    before = saved(db, "progress")
    answer("one:card", "right")
    answer("one:card", "partial")
    assert saved(db, "progress") == before
    answer("one:card", "wrong")
    missed = saved(db, "progress")
    assert missed[0]["due"] < before[0]["due"]
    answer("one:card", "wrong")
    assert saved(db, "progress") == missed
    assert [a["rating"] for a in saved(db, "attempts")] == ["good", None, None, "again", None]


def test_sending_twice_saves_once(client, answer, db):
    body = answer("one:card", "right")
    assert client.post("/api/attempts", json=body).status_code == 204
    assert len(saved(db, "attempts")) == 1


def test_marks_for_parts(client, answer, db):
    answer("three:parts", "right", "wrong", durationMs=1500)
    [attempt] = saved(db, "attempts")
    assert attempt["result"] == "partial"
    assert attempt["parts"] == {"back": "right", "past": "wrong"}
    assert (attempt["rating"], attempt["duration_ms"]) == ("hard", 1500)
    answer("three:parts", "right", status=409)


def test_using_the_hint_limits_the_result(client, answer, db, clock):
    answer("one:card", "right", hintUsed=True)
    answer("two:card", "wrong", hintUsed=True)
    answer("three:parts", "right", "right", hintUsed=True)
    answer("three:card", "right")
    attempts = saved(db, "attempts")
    assert [(a["result"], a["rating"], a["hint_used"]) for a in attempts] == [
        ("partial", "hard", True), ("wrong", "again", True), ("partial", "hard", True), ("right", "good", False),
    ]
    assert attempts[2]["parts"] == {"back": "right", "past": "right"}
    clock.tomorrow()
    assert home(client)["waiting"]["due"] == 3


def test_the_response_is_kept(client, answer, db):
    answer("one:card", "wrong", response="wun")
    answer("two:card", "right", response="t\0wo")
    answer("three:card", "right")
    assert [a["response"] for a in saved(db, "attempts")] == ["wun", "two", None]


def test_late_answers_count_for_the_day_they_were_given(client, answer, db, clock):
    clock.now += timedelta(days=3)
    answer("one:card", "wrong", secondsAgo=2 * 86400)
    [attempt] = saved(db, "attempts")
    assert attempt["answered_at"] == clock.now - timedelta(days=2)
    assert home(client)["waiting"]["due"] == 1


def test_an_answer_that_arrives_after_a_later_one(client, answer, db, clock):
    answer("one:card", "right")
    before = saved(db, "progress")
    answer("one:card", "right", secondsAgo=86400)
    assert saved(db, "progress") == before
    answer("one:card", "wrong", secondsAgo=86400)
    assert home(client)["sections"][0]["waiting"]["nextDueInDays"] == 1


def test_undo(client, answer, db, clock):
    first = answer("one:card", "wrong")
    before = saved(db, "progress")
    clock.tomorrow()
    second = answer("one:card", "right")
    assert client.delete(f"/api/attempts/{first['id']}").status_code == 409
    for _ in range(2):  # A retry does no harm.
        assert client.delete(f"/api/attempts/{second['id']}").status_code == 204
    drop = lambda rows: [{k: v for k, v in r.items() if k != "updated_at"} for r in rows]  # noqa: E731
    assert drop(saved(db, "progress")) == drop(before)
    assert client.delete(f"/api/attempts/{first['id']}").status_code == 204
    assert saved(db, "progress") == saved(db, "attempts") == []


def test_undoing_practice_leaves_the_date_alone(client, answer, db):
    answer("one:card", "right")
    before = saved(db, "progress")
    practice = answer("one:card", "partial")
    assert client.delete(f"/api/attempts/{practice['id']}").status_code == 204
    assert saved(db, "progress") == before


def test_progress_survives_a_changed_import(client, answer, import_file, db):
    answer("one:card", "right")
    before = saved(db, "progress")
    changed = json.loads(json.dumps(CARDS))
    changed["items"][0] |= {"section": "moved", "values": {"front": "1", "back": "ONE"}}
    import_file(changed)
    assert saved(db, "progress") == before


def test_removing_an_item_or_collection_removes_its_progress(client, answer, import_file, db):
    answer("one:card", "right")
    answer("two:card", "right")
    import_file({**CARDS, "items": CARDS["items"][1:]}, remove_missing=True)
    assert len(saved(db, "progress")) == len(saved(db, "attempts")) == 1
    client.delete("/api/collections/cards")
    assert saved(db, "progress") == saved(db, "attempts") == []


@pytest.mark.parametrize("question", ["nope:card", "one:nope", "one", ""])
def test_unknown_question(answer, question):
    answer(question, "right", status=404)


@pytest.mark.parametrize("bad", [{"marks": []}, {"marks": ["good"]}, {"secondsAgo": -1}, {"id": "x"}])
def test_bad_answers_are_refused(client, cards, bad):
    body = {"id": str(uuid4()), "collection": "cards", "question": "one:card", "marks": ["right"], **bad}
    assert client.post("/api/attempts", json=body).status_code == 422


def test_answers_need_a_login_but_config_does_not(visitor):
    assert visitor.post("/api/attempts", json={}).status_code == 401
    assert visitor.delete(f"/api/attempts/{uuid4()}").status_code == 401
    assert visitor.get("/api/config").json() == {"batchSize": 20, "maxBatchSize": 500}


def test_the_database_matches_the_models(database):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.database import engine
    from app.models import Base

    with engine().connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
