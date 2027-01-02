"""Describes a collection's sections and how much there is to study."""

from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime

from app.schemas import Collection, CollectionSummary, Section, SectionSummary
from app.services.questions import question_id, templates_for
from app.services.scheduling import Schedule, waiting


def with_parents(path: str) -> list[str]:
    """'a/b/c' gives 'a', 'a/b' and 'a/b/c'."""
    parts = path.split("/")
    return ["/".join(parts[:depth]) for depth in range(1, len(parts) + 1)]


def all_sections(sections: list[Section], used: list[str]) -> list[Section]:
    """Adds sections that are only implied by a path, each after its parent."""
    names = {s.path: s.name for s in sections}
    ordered: dict[str, str] = {}
    for path in [*names, *used]:
        for part in with_parents(path):
            ordered.setdefault(part, names.get(part, part.rpartition("/")[2]))
    return [Section(path=path, name=name) for path, name in ordered.items()]


def summarise(collection: Collection, progress: Mapping[str, Schedule], now: datetime) -> CollectionSummary:
    questions: dict[str | None, list[str]] = defaultdict(list)
    for item in collection.items:
        ids = [question_id(item, template) for template in templates_for(collection, item)]
        for path in [None, *(with_parents(item.section) if item.section else [])]:
            questions[path] += ids
    sections = all_sections(collection.sections, [i.section for i in collection.items if i.section])

    def children_of(parent: str) -> list[SectionSummary]:
        return [
            SectionSummary(
                path=s.path,
                name=s.name,
                question_count=len(questions[s.path]),
                waiting=waiting(questions[s.path], progress, now),
                children=children_of(s.path),
            )
            for s in sections
            if s.path.rpartition("/")[0] == parent
        ]

    return CollectionSummary(
        key=collection.key,
        name=collection.name,
        description=collection.description,
        question_count=len(questions[None]),
        waiting=waiting(questions[None], progress, now),
        sections=children_of(""),
    )
