import copy
import json

import pytest
from sqlalchemy import text

from app.services.files import EXAMPLES, MAX_SIZE, check, read_json, samples
from app.services.instructions import NEW

CARDS = {
    "version": 1,
    "key": "cards",
    "name": "Cards",
    "description": "Some cards",
    "sections": [{"path": "a", "name": "Section A"}],
    "items": [
        {"key": "one", "section": "a/b", "values": {"front": "1", "back": "one"}},
        {"key": "two", "values": {"front": "2", "back": "two"}, "tags": ["even"]},
    ],
}


def cards(**changes):
    return {**copy.deepcopy(CARDS), **changes}


def preview(client, content, **options):
    body = {"content": content if isinstance(content, str) else json.dumps(content), **options}
    return client.post("/api/imports/preview", json=body)


def problems(client, content):
    response = preview(client, content)
    assert response.status_code == 422
    return response.json()["problems"]


def rows(db, table):
    with db.connect() as connection:
        return {r.key: r.id for r in connection.execute(text(f"select key, id from {table}"))}


def exported(client, key="cards"):
    return client.get(f"/api/collections/{key}/export").json()


NOTHING = {"added": [], "changed": [], "otherChanges": [], "missing": []}


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.json")), ids=lambda p: p.stem)
def test_exporting_and_importing_again_changes_nothing(client, import_file, path):
    original = path.read_text(encoding="utf-8")
    first = import_file(original)
    assert first["isNew"] and first["added"]
    copy_of_it = client.get(f"/api/collections/{path.stem}/export")
    assert f'filename="{path.stem}.json"' in copy_of_it.headers["content-disposition"]
    for content in (original, copy_of_it.text):
        again = preview(client, content).json()
        assert {k: again[k] for k in NOTHING} == NOTHING
        assert again["unchanged"] == len(first["added"])
    import_file(copy_of_it.text)
    assert client.get(f"/api/collections/{path.stem}/export").text == copy_of_it.text


def test_preview_saves_nothing(client, db):
    assert preview(client, cards()).status_code == 200
    assert rows(db, "collections") == {}


def test_updating_keeps_the_same_rows(client, import_file, db):
    import_file(cards())
    before = rows(db, "items")
    items = copy.deepcopy(CARDS["items"])
    items[0]["values"]["back"] = "uno"
    items[0]["section"] = "c"
    result = import_file(cards(items=[*items, {"key": "three", "values": {"front": "3", "back": "three"}}]))
    assert result["added"] == ["3"]
    assert result["changed"] == [
        {
            "title": "1",
            "changes": [
                {"label": "Back", "before": "one", "after": "uno"},
                {"label": "Section", "before": "a/b", "after": "c"},
            ],
        }
    ]
    assert result["otherChanges"] == ["Section added: c"]
    after = rows(db, "items")
    assert before.items() <= after.items()
    assert exported(client)["items"][0]["section"] == "c"


def test_missing_items_are_kept_unless_asked(client, import_file):
    import_file(cards())
    one = cards(items=CARDS["items"][:1])
    assert import_file(one)["missing"] == ["2"]
    assert [i["key"] for i in exported(client)["items"]] == ["one", "two"]
    import_file(one, removeMissing=True)
    assert [i["key"] for i in exported(client)["items"]] == ["one"]


def test_removing_covers_templates_types_and_sections(client, import_file, german, db):
    data = exported(client, "german-basics")
    data["itemTypes"] = [t for t in data["itemTypes"] if t["key"] == "noun"]
    data["itemTypes"][0]["templates"] = data["itemTypes"][0]["templates"][:1]
    data["items"] = [i for i in data["items"] if i.get("section") == "nouns/food"]
    data["sections"] = [s for s in data["sections"] if s["path"].startswith("nouns")]
    kept = {i["key"]: rows(db, "items")[i["key"]] for i in data["items"]}
    result = import_file(data, removeMissing=True)
    assert {"Item type removed: Verb", "Section removed: verbs/sports", "Noun question removed: Plural"} <= set(
        result["otherChanges"]
    )
    assert exported(client, "german-basics") == data
    assert rows(db, "items") == kept


def test_adding_items_without_repeating_the_types(client, import_file, german):
    new = {"key": "messer", "type": "noun", "section": "nouns/kitchen",
           "values": {"word": "Messer", "meaning": ["knife"], "gender": "das"}}
    result = import_file({"version": 1, "key": "german-basics", "name": "German basics", "items": [new]})
    assert (result["added"], result["changed"]) == (["Messer"], [])
    assert result["otherChanges"] == ["Section added: nouns/kitchen"]
    data = exported(client, "german-basics")
    assert data["description"] and len(data["itemTypes"]) == 3
    assert {"path": "nouns", "name": "Nouns"} in data["sections"]


def test_result_must_fit_with_what_is_already_there(client, import_file, german):
    data = exported(client, "german-basics")
    data["itemTypes"][0]["fields"][3]["required"] = True
    data["items"] = [i for i in data["items"] if i["key"] != "milch"]
    found = problems(client, data)
    assert "already in this collection" in found[0]
    assert found[1:] == ["item 'milch': field 'plural' is required"]


def test_item_type_cannot_change(client, import_file, german):
    data = exported(client, "german-basics")
    item = next(i for i in data["items"] if i["key"] == "hund")
    item.update(type="rule", values={"question": "q", "explanation": "e"})
    assert problems(client, data) == ["item 'hund': its type cannot change from 'noun' to 'rule'"]


def test_stale_preview_is_refused(client, import_file, db):
    body = {"content": json.dumps(cards(name="Other"))}
    old = client.post("/api/imports/preview", json=body).json()["fingerprint"]
    import_file(cards())
    assert client.post("/api/imports", json={**body, "fingerprint": old}).status_code == 409
    assert exported(client)["name"] == "Cards"


def test_failed_save_leaves_nothing_behind(client, db, monkeypatch):
    from app.services import library

    def save_then_fail(*args):
        real(*args)
        raise RuntimeError("no")

    real = library.save
    monkeypatch.setattr(library, "save", save_then_fail)
    fingerprint = preview(client, cards()).json()["fingerprint"]
    with pytest.raises(RuntimeError):
        client.post("/api/imports", json={"content": json.dumps(cards()), "fingerprint": fingerprint})
    assert rows(db, "collections") == rows(db, "items") == {}


@pytest.mark.parametrize("wrapped", ["```json\n{}\n```", "Here you go:\n\n```\n{}\n```\nEnjoy!", "\ufeff{}", "\n {} \n"])
def test_pasted_from_an_ai(client, wrapped):
    assert preview(client, wrapped.replace("{}", json.dumps(cards(), indent=2))).status_code == 200


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("", "not valid JSON"),
        ('{"version": 1,\n "key" 2}', "Line 2, column 8"),
        ("[]", "must start with {"),
        ("[" * 100_000, "not valid JSON"),
        (json.dumps(cards(items=[{"key": "a", "values": {"front": "\0", "back": "x"}}])), "cannot be saved"),
        (json.dumps(cards(items=[{"key": "a", "values": {"front": "\ud800", "back": "x"}}])), "cannot be saved"),
        ('{"version": NaN}', "not valid JSON"),
        (" " * (MAX_SIZE + 1), "larger than 3 MB"),
        ('{"version": 1, "key": ["x"], "name": "x", "items": []}', "'key'"),
    ],
)
def test_bad_files(client, content, message):
    assert message in problems(client, content)[0]


def test_delete(client, import_file, german, db):
    import_file(cards())
    assert client.delete("/api/collections/german-basics").status_code == 204
    assert client.delete("/api/collections/german-basics").status_code == 404
    assert [c["key"] for c in client.get("/api/collections").json()] == ["cards"]
    assert set(rows(db, "items")) == {"one", "two"}


def test_samples(client):
    assert {s["key"] for s in client.get("/api/samples").json()} == {s.key for s in samples()}


def test_ai_instructions(client, import_file, german):
    # The examples given to the AI must themselves be right.
    blocks = NEW.split("```json\n")[1:]
    assert len(blocks) == 2
    for block in blocks:
        check(read_json(block.split("```")[0]))
    assert client.get("/api/instructions").text.startswith(NEW)
    german_text = client.get("/api/instructions?collection=german-basics").text
    assert "hund, katze" in german_text and "{keys}" not in german_text
    check(read_json(german_text))
    assert client.get("/api/instructions?collection=nope").status_code == 404


def test_large_collection(client, import_file):
    items = [
        {"key": f"i{n}", "section": f"s{n % 40}/t{n % 7}", "values": {"front": str(n), "back": "x"}} for n in range(10_000)
    ]
    assert len(import_file(cards(items=items))["added"]) == 10_000
    assert client.get("/api/collections").json()[0]["questionCount"] == 10_000


def test_adding_hints_to_cards_that_had_none(client, import_file, db):
    """Simple collections from before hints existed keep their two fields until a file adds more."""
    old_type = {
        "key": "basic",
        "name": "Basic",
        "fields": [{"key": "front", "label": "Front", "required": True}, {"key": "back", "label": "Back", "required": True}],
        "templates": [{"key": "card", "type": "flip", "prompt": "{{front}}", "answer": "back"}],
    }
    import_file(cards(itemTypes=[old_type]))
    before = rows(db, "items"), rows(db, "templates")
    hinted = cards()
    hinted["items"][0]["values"]["hint"] = "Not zero"
    assert problems(client, hinted) == ["item 'one': there is no field 'hint'"]

    new_type = copy.deepcopy(old_type)
    new_type["fields"].append({"key": "hint", "label": "Hint"})
    new_type["templates"][0]["hint"] = "{{hint}}"
    shown = import_file({**hinted, "itemTypes": [new_type]})
    assert shown["changed"] == [{"title": "1", "changes": [{"label": "Hint", "before": "", "after": "Not zero"}]}]
    assert (rows(db, "items"), rows(db, "templates")) == before
    questions = client.get("/api/collections/cards/session").json()["questions"]
    assert {q["itemKey"]: [p["text"] for p in q["hint"]] for q in questions} == {"one": ["Not zero"], "two": []}


def test_ai_instructions_contain_valid_hints():
    for block in NEW.split("```json\n")[1:]:
        collection = check(read_json(block.split("```")[0]))
        assert any("hint" in key for item in collection.items for key in item.values)
