"""Turns items and templates into questions, and picks a session's worth."""

from random import Random

from app.schemas import PLACEHOLDER, Answer, Collection, Item, ItemType, Phrase, Question, Template

# Exercise types the app can show so far. Templates of other types are skipped.
SUPPORTED = {"flip"}

# How many other questions to put between two about the same item, where possible.
SIBLING_GAP = 3


def questions_for(collection: Collection, section: str | None = None) -> list[Question]:
    """Every question in the collection, or in one section and everything below it."""
    return [
        build_question(collection, item, collection.item_type(item), template)
        for item in collection.items
        if in_section(item, section)
        for template in templates_for(collection, item)
    ]


def templates_for(collection: Collection, item: Item) -> list[Template]:
    """The templates that can ask about this item."""
    return [
        template
        for template in collection.item_type(item).templates
        if template.enabled and template.type in SUPPORTED and has_values(item, template)
    ]


def in_section(item: Item, section: str | None) -> bool:
    return section is None or f"{item.section or ''}/".startswith(f"{section}/")


def has_values(item: Item, template: Template) -> bool:
    return all(key in item.values for key in [*template.prompt_fields, *template.answer])


def build_question(collection: Collection, item: Item, item_type: ItemType, template: Template) -> Question:
    def phrase(key: str) -> Phrase:
        value = item.values[key]
        text = ", ".join(value) if isinstance(value, list) else value
        return Phrase(text=text, lang=item_type.field(key).lang or collection.lang)

    # Splitting on a pattern with one group gives fixed text and field keys in turn.
    pieces = PLACEHOLDER.split(template.prompt)
    prompt = [
        phrase(piece) if i % 2 else Phrase(text=piece, lang=collection.lang)
        for i, piece in enumerate(pieces)
        if piece
    ]
    return Question(
        id=f"{item.key}:{template.key}",
        item_key=item.key,
        type=template.type,
        label=Phrase(text=template.name, lang=collection.lang) if template.name else None,
        prompt=prompt,
        answers=[
            Answer(key=key, label=item_type.field(key).label, **phrase(key).model_dump())
            for key in template.answer
        ],
    )


def pick_session(questions: list[Question], limit: int, rng: Random | None = None) -> list[Question]:
    """A random selection, with questions about the same item kept apart."""
    shuffled = list(questions)
    (rng or Random()).shuffle(shuffled)
    return spread_out(shuffled[:limit])


def spread_out(questions: list[Question]) -> list[Question]:
    waiting = list(questions)
    ordered: list[Question] = []
    while waiting:
        # Take the first question whose item was not just seen. If they all were,
        # take the one whose item was seen longest ago.
        def last_seen(q: Question) -> int:
            recent = [p.item_key for p in ordered[-SIBLING_GAP:]]
            return recent[::-1].index(q.item_key) if q.item_key in recent else SIBLING_GAP

        chosen = max(waiting, key=last_seen)
        waiting.remove(chosen)
        ordered.append(chosen)
    return ordered
