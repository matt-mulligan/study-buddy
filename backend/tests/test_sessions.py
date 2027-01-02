from datetime import UTC, datetime
from random import Random

import pytest

from app.schemas import Question
from app.services.questions import SIBLING_GAP, pick_session


NOW = datetime.now(UTC)


def make(item, template):
    return Question(
        id=f"{item}:{template}", item_key=item, type="flip", label=None, prompt=[], answers=[], hint=[], explanation=[],
    )


@pytest.mark.parametrize("seed", range(20))
def test_same_item_is_kept_apart(seed):
    questions = [make(i, t) for i in "abcdefgh" for t in "xy"]
    picked = pick_session(questions, {}, NOW, 16, practise=True, rng=Random(seed))
    assert sorted(q.id for q in picked) == sorted(q.id for q in questions)
    # The last few may have nothing else left to go between them.
    for i, question in enumerate(picked[:-SIBLING_GAP]):
        assert question.item_key not in [q.item_key for q in picked[max(0, i - 1) : i]]


def test_one_item_still_gives_every_question():
    assert len(pick_session([make("a", t) for t in "xyz"], {}, NOW, 20)) == 3


def test_collections_endpoint(client, german):
    german = next(c for c in client.get("/api/collections").json() if c["key"] == "german-basics")
    assert [s["name"] for s in german["sections"]] == ["Nouns", "Verbs", "Grammar"]
    assert german["questionCount"] == sum(s["questionCount"] for s in german["sections"])


def test_session_for_a_section(client, german):
    body = client.get("/api/collections/german-basics/session", params={"section": "verbs/sports"}).json()
    assert body["title"] == "Sports"
    assert {q["itemKey"] for q in body["questions"]} == {"laufen", "schwimmen", "spielen", "werfen"}


def test_session_limit(client, german):
    url = "/api/collections/german-basics/session"
    assert len(client.get(url).json()["questions"]) == 20
    assert len(client.get(url, params={"limit": 3}).json()["questions"]) == 3
    assert client.get(url, params={"limit": 0}).status_code == 422
    assert client.get(url, params={"limit": 501}).status_code == 422


@pytest.mark.parametrize("url", ["/api/collections/nope/session", "/api/collections/german-basics/session?section=nope"])
def test_unknown_is_404(client, german, url):
    assert client.get(url).status_code == 404
