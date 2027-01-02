"""Adds what each exercise type needs to the questions in a session."""

import unicodedata
from collections import defaultdict
from collections.abc import Iterator
from functools import cache
from random import Random
from typing import Any

from app.schemas import Collection, Item, Phrase, Question, Template, Typing

MAX_OPTIONS = 6
WRONG_FROM_OTHERS = 3
# In a large collection, looking at a few hundred random items is plenty.
LOOK_AT = 200
MAX_LETTERS = 12


def prepare(collection: Collection, questions: list[Question], rng: Random | None = None) -> list[Question]:
    exercises = Exercises(collection, rng or Random())
    return [exercises.prepare(q) for q in questions]


class Exercises:
    def __init__(self, collection: Collection, rng: Random):
        self.collection = collection
        self.rng = rng
        self.items = {i.key: i for i in collection.items}
        self.types = {t.key: t for t in collection.item_types}
        # Places to look for wrong options.
        self.groups: dict[tuple, list[Item]] = defaultdict(list)
        for item in collection.items:
            self.groups["type", item.type].append(item)
            self.groups["section", item.type, item.section].append(item)
            for tag in set(item.tags):
                self.groups["tag", item.type, tag].append(item)
        self.letters = cache(self.find_letters)

    def prepare(self, question: Question) -> Question:
        item_key, _, template_key = question.id.partition(":")
        item = self.items[item_key]
        template = next(t for t in self.types[item.type].templates if t.key == template_key)
        if template.type == "choice":
            options = self.options(item, template, question.answers[0])
            return question.model_copy(update={"options": options} if len(options) > 1 else {"type": "flip"})
        if template.type == "typed":
            case_sensitive = template.options.get("caseSensitive") is True
            typing = Typing(
                accepted=values(item.values[template.answer[0]]),
                case_sensitive=case_sensitive,
                letters=self.letters(item.type, template.answer[0], case_sensitive),
            )
            return question.model_copy(update={"typing": typing})
        return question

    def options(self, item: Item, template: Template, answer: Phrase) -> list[Phrase]:
        key = template.answer[0]
        source = template.options.get("from")
        if source:
            wrong = distinct(values(item.values.get(source)), besides=answer.text)
            texts = [answer.text, *self.some(wrong, MAX_OPTIONS - 1)]
            self.rng.shuffle(texts)
        elif choices := self.types[item.type].field(key).choices:
            wrong = self.some(distinct(choices, besides=answer.text), MAX_OPTIONS - 1)
            # A familiar order, so that nobody has to hunt for the one they want.
            texts = [c for c in dict.fromkeys(choices) if c == answer.text or c in wrong]
        else:
            texts = [answer.text, *self.from_others(item, template, answer.text)]
            self.rng.shuffle(texts)
        return [Phrase(text=text, lang=answer.lang) for text in texts]

    def some(self, texts: list[str], count: int) -> list[str]:
        return texts if len(texts) <= count else self.rng.sample(texts, count)

    def from_others(self, item: Item, template: Template, answer: str) -> list[str]:
        key = template.answer[0]
        found: list[str] = []
        for other in self.others(item):
            if key not in other.values or also_right(item, other, template):
                continue
            text = ", ".join(values(other.values[key]))
            found = distinct([*found, text], besides=answer)
            if len(found) == WRONG_FROM_OTHERS:
                break
        return found

    def others(self, item: Item) -> Iterator[Item]:
        """The most similar first, as those make the best wrong options."""
        places = [("section", item.type, item.section), *(("tag", item.type, t) for t in item.tags), ("type", item.type)]
        for place in places:
            group = self.groups[place]
            yield from self.rng.sample(group, min(len(group), LOOK_AT))

    def find_letters(self, item_type: str, key: str, case_sensitive: bool) -> list[str]:
        found = set()
        for item in self.groups["type", item_type]:
            for value in values(item.values.get(key)):
                text = unicodedata.normalize("NFC", value)
                found |= {c for c in (text if case_sensitive else text.lower()) if c.isalpha() and not c.isascii()}
        return sorted(found, key=lambda c: (c.lower(), c)) if len(found) <= MAX_LETTERS else []


def values(value: Any) -> list[str]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def same(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def distinct(texts: list[str], besides: str | None = None) -> list[str]:
    """Leaves out repeats, and anything that reads the same as `besides`."""
    seen = set() if besides is None else {same(besides)}
    found = []
    for text in texts:
        if same(text) not in seen:
            seen.add(same(text))
            found.append(text)
    return found


def overlap(a: Any, b: Any) -> bool:
    return not {same(v) for v in values(a)}.isdisjoint(same(v) for v in values(b))


def also_right(item: Item, other: Item, template: Template) -> bool:
    """Whether another item's answer would be right here too."""
    if other.key == item.key or overlap(item.values[template.answer[0]], other.values[template.answer[0]]):
        return True
    asked = template.prompt_fields
    return bool(asked) and all(overlap(item.values[key], other.values.get(key)) for key in asked)
