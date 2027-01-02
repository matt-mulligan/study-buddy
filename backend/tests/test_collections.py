import copy
from datetime import UTC, datetime

import pytest

from app.schemas import Collection
from app.services.collections import summarise
from app.services.files import EXAMPLES, BadFile, check, samples
from app.services.questions import questions_for

SAMPLE = {
    "version": 1,
    "key": "sample",
    "name": "Sample",
    "itemTypes": [
        {
            "key": "noun",
            "name": "Noun",
            "fields": [
                {"key": "word", "label": "Word", "required": True, "lang": "de"},
                {"key": "meaning", "label": "Meaning", "type": "list", "required": True},
                {"key": "gender", "label": "Gender", "type": "choice", "choices": ["der", "die", "das"]},
                {"key": "plural", "label": "Plural"},
            ],
            "templates": [
                {"key": "recognise", "name": "Recognise", "type": "flip", "prompt": "{{word}}", "answer": "meaning"},
                {"key": "plural", "name": "Plural", "type": "flip", "prompt": "Plural of {{word}}", "answer": "plural"},
                {"key": "gender", "name": "Gender", "type": "choice", "prompt": "{{word}}", "answer": "gender"},
            ],
        }
    ],
    "items": [
        {"key": "hund", "section": "a/b", "values": {"word": "Hund", "meaning": ["dog", "hound"], "plural": "Hunde"}},
        {"key": "milch", "section": "a", "values": {"word": "Milch", "meaning": ["milk"]}},
        {"key": "ei", "section": "ab", "values": {"word": "Ei", "meaning": ["egg"]}},
    ],
}


def phrases(items):
    return [(p.text, p.lang) for p in items]


def ids(collection, section=None):
    return [q.id for q in questions_for(collection, section)]


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.json")), ids=lambda p: p.stem)
def test_examples_are_valid(path):
    collection = Collection.model_validate_json(path.read_text(encoding="utf-8"))
    assert collection.key == path.stem
    assert questions_for(collection)


def test_example_keys_do_not_clash():
    assert len({s.key for s in samples()}) == len(list(EXAMPLES.glob("*.json"))) > 0


def test_questions_skip_missing_values():
    assert ids(Collection.model_validate(SAMPLE)) == ["hund:recognise", "hund:plural", "milch:recognise", "ei:recognise"]


def test_question_text_and_language():
    recognise, plural, *_ = questions_for(Collection.model_validate(SAMPLE))
    assert phrases(recognise.prompt) == [("Hund", "de")]
    assert phrases(recognise.answers) == [("dog, hound", "en")]
    assert phrases(plural.prompt) == [("Plural of ", "en"), ("Hund", "de")]


def test_collection_language_is_the_default():
    recognise, plural, *_ = questions_for(Collection.model_validate({**SAMPLE, "lang": "fr"}))
    assert (recognise.label.lang, recognise.answers[0].lang, plural.prompt[0].lang) == ("fr", "fr", "fr")
    assert recognise.prompt[0].lang == "de"


def test_several_answers():
    data = change(("itemTypes", 0, "templates", 0, "answer"), ["meaning", "plural"])
    questions = questions_for(Collection.model_validate(data))
    assert [(a.key, a.label, a.text) for a in questions[0].answers] == [
        ("meaning", "Meaning", "dog, hound"),
        ("plural", "Plural", "Hunde"),
    ]
    # Milk has no plural, so it cannot be asked for both.
    assert "milch:recognise" not in [q.id for q in questions]


def with_help(hint="Like an English {{note}}", explanation="{{word}}: {{note}}"):
    data = change(("itemTypes", 0, "templates", 0, "hint"), hint)
    data["itemTypes"][0]["templates"][0]["explanation"] = explanation
    data["itemTypes"][0]["fields"].append({"key": "note", "label": "Note"})
    data["items"][0]["values"]["note"] = "hunting dog"
    return data


def test_hints_and_explanations():
    hund, plural, milch, _ = questions_for(Collection.model_validate(with_help()))
    assert phrases(hund.hint) == [("Like an English ", "en"), ("hunting dog", "en")]
    assert phrases(hund.explanation) == [("Hund", "de"), (": ", "en"), ("hunting dog", "en")]
    # Without the note there is no help, but the question is still asked.
    assert (milch.id, milch.hint, milch.explanation) == ("milch:recognise", [], [])
    assert (plural.hint, plural.explanation) == ([], [])


def test_a_hint_cannot_use_the_answer():
    with pytest.raises(BadFile) as error:
        check(with_help(hint="It means {{meaning}}"))
    assert error.value.problems == ["template 'recognise': the hint gives away the answer, as it uses 'meaning'"]
    check(with_help(explanation="It means {{meaning}}"))


def test_basic_cards_can_have_help():
    values = {"front": "Gold", "back": "Au", "hint": "Two letters", "explanation": "From aurum"}
    data = {"version": 1, "key": "c", "name": "C", "items": [{"key": "gold", "values": values}]}
    [question] = questions_for(Collection.model_validate(data))
    assert phrases(question.hint) == [("Two letters", "en")]
    assert phrases(question.explanation) == [("From aurum", "en")]


def test_section_includes_everything_below_but_not_similar_names():
    collection = Collection.model_validate(SAMPLE)
    assert ids(collection, "a") == ["hund:recognise", "hund:plural", "milch:recognise"]
    assert ids(collection, "a/b") == ["hund:recognise", "hund:plural"]


def test_summary_builds_the_section_tree():
    summary = summarise(Collection.model_validate(SAMPLE), {}, datetime.now(UTC))
    assert [(s.path, s.question_count) for s in summary.sections] == [("a", 3), ("ab", 1)]
    assert [s.path for s in summary.sections[0].children] == ["a/b"]


def test_basic_type_is_used_when_none_are_defined():
    collection = Collection.model_validate(
        {"version": 1, "key": "c", "name": "C", "items": [{"key": "gold", "values": {"front": "Gold", "back": "Au"}}]}
    )
    assert ids(collection) == ["gold:card"]


def change(path, value):
    data = copy.deepcopy(SAMPLE)
    target = data
    for step in path[:-1]:
        target = target[step]
    target[path[-1]] = value
    return data


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("items", 0, "values"), {"word": "Hund"}, "item 'hund': field 'meaning' is required"),
        (("items", 0, "values", "meaning"), "dog", "item 'hund': field 'meaning' must be a list"),
        (("items", 0, "values", "gender"), "dat", "item 'hund': field 'gender' must be one of der, die, das"),
        (("items", 0, "values", "wrod"), "x", "item 'hund': there is no field 'wrod'"),
        (("items", 0, "type"), "verb", "item 'hund': there is no item type 'verb'"),
        (("items", 1, "key"), "hund", "item 'hund' appears more than once"),
        (("itemTypes", 0, "templates", 0, "prompt"), "{{wrod}}", "template 'recognise': there is no field 'wrod'"),
        (("itemTypes", 0, "templates", 0, "answer"), ["meaning", "wrod"], "there is no field 'wrod'"),
        (("itemTypes", 0, "templates", 0, "answer"), ["meaning", "meaning"], "'meaning' appears more than once"),
        (("itemTypes", 0, "templates", 0, "hint"), "{{wrod}}", "template 'recognise': there is no field 'wrod'"),
        (("itemTypes", 0, "templates", 2, "answer"), ["gender", "word"], "only 'flip' can have several answers"),
        (("itemTypes", 0, "templates", 2, "options"), {"form": "plural"}, "template 'gender': 'choice' has no option 'form'"),
        (("itemTypes", 0, "templates", 2, "options"), {"from": 3}, "option 'from' must be the key of a field"),
        (("itemTypes", 0, "templates", 2, "options"), {"from": "wrod"}, "there is no field 'wrod'"),
    ],
)
def test_mistakes_are_named(path, value, message):
    with pytest.raises(BadFile) as error:
        check(change(path, value))
    assert any(message in problem for problem in error.value.problems), error.value.problems


def test_every_mistake_is_listed():
    data = change(("items", 0, "values"), {"word": "Hund"})
    data["items"][1]["values"]["gender"] = "dat"
    data["itemTypes"][0]["templates"][0]["answer"] = "wrod"
    with pytest.raises(BadFile) as error:
        check(data)
    assert len(error.value.problems) == 3


@pytest.mark.parametrize(
    ("path", "value", "place"),
    [
        (("items", 1, "values"), "x", "item 'milch', 'values': "),
        (("items", 1, "colour"), "x", "item 'milch', 'colour': "),
        (("itemTypes", 0, "templates", 1, "type"), "quiz", "item type 'noun', template 'plural', 'type': "),
        (("items", 1, "key"), "Bad Key", "item 'Bad Key', 'key': "),
        (("version",), 2, "'version': "),
    ],
)
def test_places_are_described(path, value, place):
    with pytest.raises(BadFile) as error:
        check(change(path, value))
    assert error.value.problems[0].startswith(place)
