"""Reads and writes collection files, and says clearly what is wrong with bad ones."""

import json
import re
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.schemas import Collection, Sample

EXAMPLES = Path(__file__).parents[2] / "examples"

# Vercel accepts requests of up to 4.5 MB, and quoting the file makes it larger.
MAX_SIZE = 3_000_000
MAX_PROBLEMS = 50

# AI chats usually wrap JSON in a code block, often with a sentence before it.
CODE_BLOCK = re.compile(r"```(?:json)?[ \t]*\n(.*?)\n[ \t]*```", re.DOTALL)

# What to call the things in a file's lists.
LIST_NAMES = {"items": "item", "itemTypes": "item type", "templates": "template", "fields": "field", "sections": "section"}


class BadFile(Exception):
    def __init__(self, problems: list[str]):
        super().__init__(problems[0])
        self.problems = problems[:MAX_PROBLEMS]
        if len(problems) > MAX_PROBLEMS:
            self.problems.append(f"…and {len(problems) - MAX_PROBLEMS} more")


def read_json(content: str) -> dict[str, Any]:
    if len(content.encode(errors="replace")) > MAX_SIZE:
        raise BadFile([f"The file is larger than {MAX_SIZE // 1_000_000} MB"])
    content = content.removeprefix("\ufeff").strip()
    if not content.startswith("{") and (block := CODE_BLOCK.search(content)):
        content = block[1]
    try:
        data = json.loads(content, parse_constant=reject_constant)
    except json.JSONDecodeError as error:
        raise BadFile([f"This is not valid JSON. Line {error.lineno}, column {error.colno}: {error.msg}"]) from None
    except (ValueError, RecursionError):
        raise BadFile(["This is not valid JSON"]) from None
    if not isinstance(data, dict):
        raise BadFile(["A collection file must start with { and end with }"])
    if not storable(data):
        raise BadFile(["The file contains characters that cannot be saved"])
    return data


def reject_constant(name: str):
    raise ValueError(f"{name} is not allowed")


def storable(value: Any) -> bool:
    """Postgres cannot store null characters or broken Unicode."""
    if isinstance(value, dict):
        return all(storable(k) and storable(v) for k, v in value.items())
    if isinstance(value, list):
        return all(map(storable, value))
    if isinstance(value, str):
        return "\0" not in value and not any("\ud800" <= c <= "\udfff" for c in value)
    return True


def check(data: dict[str, Any]) -> Collection:
    try:
        return Collection.model_validate(data)
    except ValidationError as error:
        problems = []
        for e in error.errors():
            if e["type"] == "value_error" and not e["loc"]:
                problems += str(e["ctx"]["error"]).split("\n")
            else:
                problems.append(f"{describe_place(data, e['loc'])}: {e['msg']}")
        raise BadFile(problems) from None


def describe_place(data: Any, loc: tuple[int | str, ...]) -> str:
    """Turns ('items', 3, 'values') into "item 'hund', 'values'"."""
    words: list[str] = []
    for step in loc:
        try:
            data = data[step]
        except (KeyError, IndexError, TypeError):
            data = None
        if isinstance(step, int):
            name = LIST_NAMES.get(words.pop().strip("'"), "entry") if words else "entry"
            key = data.get("key", data.get("path")) if isinstance(data, dict) else None
            words.append(f"{name} '{key}'" if isinstance(key, str) else f"{name} number {step + 1}")
        else:
            words.append(f"'{step}'")
    return ", ".join(words) or "The file"


def write(collection: Collection) -> str:
    """The file for a collection, with one item per line so that changes are easy to see."""
    data = collection.model_dump(by_alias=True, exclude_defaults=True, exclude_none=True)
    items = data.pop("items")
    for item_type in data.get("itemTypes", []):
        for template in item_type["templates"]:
            if len(template["answer"]) == 1:
                template["answer"] = template["answer"][0]
    head = json.dumps(data, ensure_ascii=False, indent=2).removesuffix("\n}")
    lines = ",\n".join(f"    {json.dumps(item, ensure_ascii=False)}" for item in items)
    return f'{head},\n  "items": [\n{lines}\n  ]\n}}\n' if items else f'{head},\n  "items": []\n}}\n'


@cache
def samples() -> list[Sample]:
    found = []
    for path in sorted(EXAMPLES.glob("*.json")):
        content = path.read_text(encoding="utf-8")
        c = check(read_json(content))
        found.append(
            Sample(key=c.key, name=c.name, description=c.description, item_count=len(c.items), content=content)
        )
    return found
