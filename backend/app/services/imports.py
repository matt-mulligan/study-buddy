"""Works out what a collection file would change, without changing anything."""

import hashlib
from collections.abc import Callable, Iterator
from typing import Any

from app.schemas import Change, Collection, ImportPreview, Item, ItemChange, ItemType
from app.services import files
from app.services.collections import all_sections


def plan(content: str, find: Callable[[str], Collection | None], remove_missing: bool) -> tuple[Collection, ImportPreview]:
    """The collection as it would be after the import, and a description of what would change."""
    data = files.read_json(content)
    key = data.get("key")
    current = find(key) if isinstance(key, str) else None
    if current and "itemTypes" not in data:
        # A file can add items to a collection without repeating how its items work.
        data = {**data, "itemTypes": [t.model_dump(by_alias=True) for t in current.item_types]}
    incoming = files.check(data)
    merged = merge(current, incoming, remove_missing) if current else incoming
    used = [i.section for i in merged.items if i.section]
    merged.sections = all_sections(merged.sections, used)
    return merged, describe(current, incoming, merged)


def merge(current: Collection, incoming: Collection, remove_missing: bool) -> Collection:
    types = {t.key: t for t in current.item_types}
    old_items = {i.key: i for i in current.items}
    changed_type = [
        f"item '{i.key}': its type cannot change from '{old.type}' to '{i.type}'"
        for i in incoming.items
        if (old := old_items.get(i.key)) and old.type != i.type
    ]
    if changed_type:
        raise files.BadFile(changed_type)

    keep = not remove_missing
    item_types = [
        t.model_copy(update={"templates": combine(types[t.key].templates, t.templates, keep)}) if t.key in types else t
        for t in incoming.item_types
    ]
    items = combine(current.items, incoming.items, keep)

    # Sections that the file does not name keep the name they have now.
    named = {s.path for s in incoming.sections}
    used = {s.path for s in all_sections([], [i.section for i in items if i.section])}
    kept = [s for s in current.sections if s.path not in named and (keep or s.path in used)]
    sections = combine(current.sections, [*incoming.sections, *kept], keep=False)

    merged = {
        "version": 1,
        "key": current.key,
        "name": incoming.name,
        "description": incoming.description if "description" in incoming.model_fields_set else current.description,
        "lang": incoming.lang if "lang" in incoming.model_fields_set else current.lang,
        "itemTypes": combine(current.item_types, item_types, keep),
        "sections": sections,
        "items": items,
    }
    dumped = {k: [v.model_dump(by_alias=True) for v in value] if isinstance(value, list) else value for k, value in merged.items()}
    try:
        return files.check(dumped)
    except files.BadFile as error:
        # The file is fine by itself, so the trouble is with what is already in the app.
        note = "The file does not fit with what is already in this collection:"
        raise files.BadFile([note, *error.problems]) from None


def identity(thing: Any) -> str:
    return thing.path if hasattr(thing, "path") else thing.key


def combine(current: list, incoming: list, keep: bool) -> list:
    """Replaces matching entries. The file sets the order, unless it only has some of them."""
    new = {identity(x): x for x in incoming}
    old = {identity(x): x for x in current}
    if not keep or old.keys() <= new.keys():
        return list(new.values())
    return [new.get(k, x) for k, x in old.items()] + [x for k, x in new.items() if k not in old]


def describe(current: Collection | None, incoming: Collection, merged: Collection) -> ImportPreview:
    old = {i.key: i for i in current.items} if current else {}
    in_file = {i.key for i in incoming.items}
    added, changed, unchanged = [], [], 0
    for item in merged.items:
        item_type = merged.item_type(item)
        if item.key not in old:
            added.append(title(item_type, item))
        elif changes := list(item_changes(item_type, old[item.key], item)):
            changed.append(ItemChange(title=title(item_type, item), changes=changes))
        elif item.key in in_file:
            unchanged += 1
    return ImportPreview(
        key=merged.key,
        name=merged.name,
        is_new=current is None,
        added=added,
        changed=changed,
        unchanged=unchanged,
        other_changes=list(other_changes(current, merged)) if current else [],
        missing=[title(current.item_type(i), i) for i in old.values() if i.key not in in_file],
        fingerprint=fingerprint(current),
    )


def fingerprint(collection: Collection | None) -> str:
    return hashlib.sha256(files.write(collection).encode()).hexdigest() if collection else "new"


def text(value: Any) -> str:
    return ", ".join(value) if isinstance(value, list) else value or ""


def title(item_type: ItemType, item: Item) -> str:
    """An item is known by its first value."""
    return next((text(item.values[f.key]) for f in item_type.fields if f.key in item.values), item.key)


def item_changes(item_type: ItemType, old: Item, new: Item) -> Iterator[Change]:
    pairs = [(f.label, old.values.get(f.key), new.values.get(f.key)) for f in item_type.fields]
    pairs += [("Section", old.section, new.section), ("Tags", old.tags, new.tags)]
    for label, before, after in pairs:
        if before != after:
            yield Change(label=label, before=text(before), after=text(after))


def other_changes(old: Collection, new: Collection) -> Iterator[str]:
    for what, before, after in [
        ("Name", old.name, new.name),
        ("Description", old.description, new.description),
        ("Language", old.lang, new.lang),
    ]:
        if before != after:
            yield f"{what}: “{before}” → “{after}”"

    yield from differences("Section", old.sections, new.sections, lambda s: s.path)
    yield from differences("Item type", old.item_types, new.item_types, lambda t: t.name, ignore={"templates"})
    old_types = {t.key: t for t in old.item_types}
    for t in new.item_types:
        if t.key in old_types:
            yield from differences(
                f"{t.name} question", old_types[t.key].templates, t.templates, lambda m: m.name or m.key
            )


def differences(what: str, old: list, new: list, name: Callable, ignore: set[str] | None = None) -> Iterator[str]:
    before, after = {identity(x): x for x in old}, {identity(x): x for x in new}
    for key, thing in after.items():
        if key not in before:
            yield f"{what} added: {name(thing)}"
        elif before[key].model_dump(exclude=ignore) != thing.model_dump(exclude=ignore):
            yield f"{what} changed: {name(thing)}"
    yield from (f"{what} removed: {name(thing)}" for key, thing in before.items() if key not in after)
