"""Turns items and templates into questions, and picks a session's worth."""

from collections.abc import Mapping
from datetime import datetime
from random import Random

from app.schemas import PLACEHOLDER, Answer, Collection, Item, ItemType, Phrase, Question, Template, fields_in
from app.services.scheduling import Schedule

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


def question_id(item: Item, template: Template) -> str:
    return f"{item.key}:{template.key}"


def in_section(item: Item, section: str | None) -> bool:
    return section is None or f"{item.section or ''}/".startswith(f"{section}/")


def has_values(item: Item, template: Template) -> bool:
    return all(key in item.values for key in [*template.prompt_fields, *template.answer])


def build_question(collection: Collection, item: Item, item_type: ItemType, template: Template) -> Question:
    def phrase(key: str) -> Phrase:
        value = item.values[key]
        text = ", ".join(value) if isinstance(value, list) else value
        return Phrase(text=text, lang=item_type.field(key).lang or collection.lang)

    def phrases(text: str | None) -> list[Phrase]:
        """Nothing at all if the item has no value for one of the fields."""
        if text is None or any(key not in item.values for key in fields_in(text)):
            return []
        # Splitting on a pattern with one group gives fixed text and field keys in turn.
        return [
            phrase(piece) if i % 2 else Phrase(text=piece, lang=collection.lang)
            for i, piece in enumerate(PLACEHOLDER.split(text))
            if piece
        ]

    return Question(
        id=question_id(item, template),
        item_key=item.key,
        type=template.type,
        label=Phrase(text=template.name, lang=collection.lang) if template.name else None,
        prompt=phrases(template.prompt),
        answers=[
            Answer(key=key, label=item_type.field(key).label, **phrase(key).model_dump())
            for key in template.answer
        ],
        hint=phrases(template.hint),
        explanation=phrases(template.explanation),
    )


def pick_session(
    questions: list[Question],
    progress: Mapping[str, Schedule],
    now: datetime,
    limit: int,
    *,
    practise: bool = False,
    rng: Random | None = None,
) -> list[Question]:
    """What is due, most overdue first, then new questions in the order of the file.

    Practising picks from everything at random instead.
    """
    shuffled = list(questions)
    (rng or Random()).shuffle(shuffled)
    if practise:
        return spread_out(shuffled[:limit])
    due = [q for q in shuffled if q.id in progress and progress[q.id].due <= now]
    # Many are due on the same day. Those stay shuffled, so the order gives nothing away.
    due.sort(key=lambda q: progress[q.id].due)
    new = [q for q in questions if q.id not in progress]
    return spread_out([*due, *new][:limit])


def spread_out(questions: list[Question]) -> list[Question]:
    waiting = list(questions)
    ordered: list[Question] = []
    while waiting:
        # Take the first question whose item was not just seen. If they all were,
        # take the one whose item was seen longest ago.
        recent = [q.item_key for q in ordered[-SIBLING_GAP:]][::-1]
        fresh = (q for q in waiting if q.item_key not in recent)
        chosen = next(fresh, None) or max(waiting, key=lambda q: recent.index(q.item_key))
        waiting.remove(chosen)
        ordered.append(chosen)
    return ordered
