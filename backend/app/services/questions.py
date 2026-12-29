"""Turns items and templates into questions, and picks a session's worth."""

from random import Random

from app.schemas import PLACEHOLDER, Collection, Item, ItemType, Question, Template

# Exercise types the app can show so far. Templates of other types are skipped.
SUPPORTED = {"flip"}

# How many other questions to put between two about the same item, where possible.
SIBLING_GAP = 3


def questions_for(collection: Collection, section: str | None = None) -> list[Question]:
    """Every question in the collection, or in one section and everything below it."""
    return [
        build_question(item, item_type, template)
        for item in collection.items
        if in_section(item, section)
        for item_type in [collection.item_type(item)]
        for template in item_type.templates
        if template.enabled and template.type in SUPPORTED and has_values(item, template)
    ]


def in_section(item: Item, section: str | None) -> bool:
    return section is None or f"{item.section or ''}/".startswith(f"{section}/")


def has_values(item: Item, template: Template) -> bool:
    return all(key in item.values for key in [*template.prompt_fields, template.answer])


def build_question(item: Item, item_type: ItemType, template: Template) -> Question:
    def text(key: str) -> str:
        value = item.values[key]
        return ", ".join(value) if isinstance(value, list) else value

    # The prompt is only known to be in one language when it is nothing but a field.
    only_field = PLACEHOLDER.fullmatch(template.prompt)
    return Question(
        id=f"{item.key}:{template.key}",
        item_key=item.key,
        type=template.type,
        label=template.name,
        prompt=PLACEHOLDER.sub(lambda m: text(m[1]), template.prompt),
        prompt_lang=item_type.field(only_field[1]).lang if only_field else None,
        answer=text(template.answer),
        answer_lang=item_type.field(template.answer).lang,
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
