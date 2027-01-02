from random import Random

import pytest

from app.schemas import Collection
from app.services.exercises import LOOK_AT, prepare
from app.services.questions import questions_for


def collection(items, **template):
    fields = [
        {"key": "word", "label": "Word", "lang": "de"},
        {"key": "meaning", "label": "Meaning", "type": "list"},
        {"key": "gender", "label": "Gender", "type": "choice", "choices": ["der", "die", "das"]},
        {"key": "wrong", "label": "Wrong", "type": "list"},
    ]
    template = {"key": "t", "type": "choice", "prompt": "{{word}}", "answer": "meaning", **template}
    return Collection.model_validate(
        {
            "version": 1,
            "key": "c",
            "name": "C",
            "itemTypes": [{"key": "noun", "name": "Noun", "fields": fields, "templates": [template]}],
            "items": [{"key": f"i{n}", **item} for n, item in enumerate(items)],
        }
    )


def item(word, *meaning, section=None, tags=(), **values):
    return {"section": section, "tags": list(tags), "values": {"word": word, "meaning": list(meaning), **values}}


def first(made, seed=0):
    return prepare(made, questions_for(made)[:1], Random(seed))[0]


def options(made, seed=0):
    return [o.text for o in first(made, seed).options]


ANIMALS = [item("Hund", "dog", "hound"), *(item(f"W{n}", f"m{n}") for n in range(8))]


@pytest.mark.parametrize("seed", range(10))
def test_options_from_other_items(seed):
    found = options(collection(ANIMALS), seed)
    assert len(found) == len(set(found)) == 4
    assert "dog, hound" in found


def test_options_are_shuffled():
    assert len({options(collection(ANIMALS), seed).index("dog, hound") for seed in range(30)}) == 4


@pytest.mark.parametrize("seed", range(20))
def test_nothing_else_offered_is_right(seed):
    """Running has two words here, so each would be right for the other."""
    items = [item("laufen", "to run"), item("rennen", "to run", "to race"), item("gehen", "To  Run"), item("x", "to swim"), item("laufen", "to walk")]
    assert sorted(options(collection(items), seed)) == ["to run", "to swim"]
    # The other way round: both words answer "to run".
    reverse = collection(items, prompt="{{meaning}}", answer="word")
    assert sorted(options(reverse, seed)) == ["laufen", "x"]


@pytest.mark.parametrize("seed", range(10))
def test_similar_items_come_first(seed):
    items = [item("a", "0", section="s", tags=["t"]), item("b", "1", section="s"), item("c", "2", tags=["t"])]
    items += [item(f"z{n}", f"z{n}") for n in range(20)]
    assert {"0", "1", "2"} < set(options(collection(items), seed))


def test_choices_keep_their_order():
    made = collection([item("Hund", "dog", gender="der")], answer="gender")
    assert all(options(made, seed) == ["der", "die", "das"] for seed in range(5))


def test_hand_written_options():
    made = collection([item("x", "Canberra", wrong=["Sydney", "canberra", "Perth", "Sydney"]), item("y", "Rome")], options={"from": "wrong"})
    assert sorted(options(made)) == ["Canberra", "Perth", "Sydney"]
    many = collection([item("x", "a", wrong=[str(n) for n in range(20)])], options={"from": "wrong"})
    assert len(options(many)) == 6 and "a" in options(many)


@pytest.mark.parametrize("items", [[item("Hund", "dog")], [item("Hund", "dog"), item("Köter", "dog")]])
def test_too_few_options_becomes_a_flip_card(items):
    question = first(collection(items))
    assert (question.type, question.options) == ("flip", [])


def test_typing():
    made = collection([item("Mädchen", "girl"), item("Öl", "oil"), item("Straße", "street", "road")], type="typed", prompt="{{meaning}}", answer="word")
    typing = first(made).typing
    assert (typing.accepted, typing.case_sensitive, typing.letters) == (["Mädchen"], False, ["ß", "ä", "ö"])
    strict = collection([item("Öl", "oil"), item("öde", "dull")], type="typed", prompt="{{meaning}}", answer="word", options={"caseSensitive": True})
    assert first(strict).typing.letters == ["Ö", "ö"]
    english = collection([item("Straße", "street", "road")], type="typed")
    assert (first(english).typing.accepted, first(english).typing.letters) == (["street", "road"], [])


def test_other_alphabets_get_no_letter_buttons():
    made = collection([item("привет мир как дела хорошо", "hello")], type="typed", prompt="{{meaning}}", answer="word")
    assert first(made).typing.letters == []


def test_large_collections_stay_quick():
    made = collection([item(f"w{n}", f"m{n % 2}") for n in range(LOOK_AT * 10)])
    assert len(prepare(made, questions_for(made)[:500], Random(0))) == 500


def test_session_sends_exercises(client, german):
    body = client.get("/api/collections/german-basics/session", params={"limit": 100}).json()
    kinds = {q["id"]: q for q in body["questions"]}
    assert [o["text"] for o in kinds["hund:gender"]["options"]] == ["der", "die", "das"]
    assert kinds["hund:recall"]["typing"] == {"accepted": ["Hund"], "caseSensitive": True, "letters": []}
    assert kinds["hund:recognise"]["typing"] is None
