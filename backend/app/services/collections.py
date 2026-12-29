"""Loads collections and describes their sections."""

from functools import cache
from pathlib import Path

from app.schemas import Collection, CollectionSummary, SectionSummary
from app.services.questions import questions_for

EXAMPLES = Path(__file__).parents[2] / "examples"


@cache
def all_collections() -> dict[str, Collection]:
    files = sorted(EXAMPLES.glob("*.json"))
    loaded = [Collection.model_validate_json(f.read_text(encoding="utf-8")) for f in files]
    return {c.key: c for c in sorted(loaded, key=lambda c: c.name)}


def section_names(collection: Collection) -> dict[str, str]:
    """Every section path and its name, including ones that are only implied by a longer path."""
    names = {s.path: s.name for s in collection.sections}
    paths = [*names, *(i.section for i in collection.items if i.section)]
    for path in paths:
        parts = path.split("/")
        for depth in range(1, len(parts) + 1):
            names.setdefault("/".join(parts[:depth]), parts[depth - 1])
    return names


def summarise(collection: Collection) -> CollectionSummary:
    names = section_names(collection)

    def children_of(parent: str | None) -> list[SectionSummary]:
        return [
            SectionSummary(
                path=path,
                name=name,
                question_count=len(questions_for(collection, path)),
                children=children_of(path),
            )
            for path, name in names.items()
            if (path.rpartition("/")[0] or None) == parent
        ]

    return CollectionSummary(
        key=collection.key,
        name=collection.name,
        description=collection.description,
        question_count=len(questions_for(collection)),
        sections=children_of(None),
    )
