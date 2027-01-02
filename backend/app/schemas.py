"""The collection file format, and the shapes the API returns."""

import re
from collections import Counter
from collections.abc import Iterator
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator
from pydantic.alias_generators import to_camel

PLACEHOLDER = re.compile(r"{{\s*([\w-]+)\s*}}")

Key = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+([-_][a-z0-9]+)*$")]
FieldKey = Annotated[str, StringConstraints(pattern=r"^\w[\w-]*$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
# Up to 10 levels.
SectionPath = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z0-9]+([-_][a-z0-9]+)*(/[a-z0-9]+([-_][a-z0-9]+)*){0,9}$"),
]
ExerciseType = Literal["flip", "choice", "typed"]
Result = Literal["wrong", "partial", "right"]
Lang = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)*$")]

MAX_PARTS = 6
MAX_ITEMS = 10_000


class Schema(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


# Collection files


class FieldDef(Schema):
    key: FieldKey
    label: Text
    type: Literal["text", "choice", "list"] = "text"
    required: bool = False
    choices: list[Text] | None = None
    lang: Lang | None = None

    def problem_with(self, value: Any) -> str | None:
        """Say what is wrong with an item's value for this field, if anything."""
        if self.type == "list":
            if not isinstance(value, list) or not value:
                return "must be a list with at least one value"
            if not all(isinstance(v, str) and v.strip() for v in value):
                return "must only contain text"
        elif not isinstance(value, str) or not value.strip():
            return "must be text"
        elif self.choices and value not in self.choices:
            return f"must be one of {', '.join(self.choices)}"
        return None


class Template(Schema):
    key: Key
    name: Text | None = None
    type: ExerciseType
    prompt: Text
    # Files may give one field, or a list of them.
    answer: Annotated[
        list[FieldKey],
        BeforeValidator(lambda value: [value] if isinstance(value, str) else value),
        Field(min_length=1, max_length=MAX_PARTS),
    ]
    # Both are written like the prompt, and left out if the item has no value for a field they use.
    hint: Text | None = None
    explanation: Text | None = None
    options: dict[str, Any] = {}
    enabled: bool = True

    @property
    def prompt_fields(self) -> list[str]:
        return fields_in(self.prompt)


def fields_in(text: str | None) -> list[str]:
    return PLACEHOLDER.findall(text or "")


# The options each exercise type understands, and what they must be.
OPTIONS: dict[str, dict[str, tuple[type, str]]] = {
    "flip": {},
    "choice": {"from": (str, "the key of a field")},
    "typed": {"caseSensitive": (bool, "true or false")},
}


def option_problems(template: Template) -> Iterator[str]:
    known = OPTIONS[template.type]
    for name, value in template.options.items():
        if name not in known:
            yield f"'{template.type}' has no option '{name}'"
        elif not isinstance(value, known[name][0]):
            yield f"option '{name}' must be {known[name][1]}"


class ItemType(Schema):
    key: Key
    name: Text
    fields: list[FieldDef] = Field(min_length=1)
    templates: list[Template] = Field(min_length=1)

    def field(self, key: str) -> FieldDef:
        return next(f for f in self.fields if f.key == key)

    def problems(self) -> Iterator[str]:
        yield from repeats(f"item type '{self.key}': field", [f.key for f in self.fields])
        yield from repeats(f"item type '{self.key}': template", [t.key for t in self.templates])
        for field in self.fields:
            if (field.type == "choice") != bool(field.choices):
                yield f"field '{field.key}': 'choices' is needed for, and only for, type 'choice'"
        known = {f.key for f in self.fields}
        for template in self.templates:
            where = f"template '{template.key}'"
            yield from repeats(f"{where}: answer", template.answer)
            if len(template.answer) > 1 and template.type != "flip":
                yield f"{where}: only 'flip' can have several answers"
            hint = fields_in(template.hint)
            yield from (
                f"{where}: the hint gives away the answer, as it uses '{key}'" for key in template.answer if key in hint
            )
            yield from (f"{where}: {problem}" for problem in option_problems(template))
            used = dict.fromkeys(
                [*template.prompt_fields, *template.answer, *hint, *fields_in(template.explanation)]
            )
            if isinstance(source := template.options.get("from"), str):
                used[source] = None
            yield from (f"{where}: there is no field '{key}'" for key in used if key not in known)


class Section(Schema):
    path: SectionPath
    name: Text


class Item(Schema):
    key: Key
    type: Key | None = None
    section: SectionPath | None = None
    values: dict[str, Any]
    tags: list[Text] = []


def basic_type() -> ItemType:
    return ItemType(
        key="basic",
        name="Basic",
        fields=[
            FieldDef(key="front", label="Front", required=True),
            FieldDef(key="back", label="Back", required=True),
            FieldDef(key="hint", label="Hint"),
            FieldDef(key="explanation", label="Explanation"),
        ],
        templates=[
            Template(
                key="card",
                type="flip",
                prompt="{{front}}",
                answer=["back"],
                hint="{{hint}}",
                explanation="{{explanation}}",
            )
        ],
    )


class Collection(Schema):
    version: Literal[1]
    key: Key
    name: Text
    description: str = ""
    lang: Lang = "en"
    item_types: list[ItemType] = Field(default_factory=lambda: [basic_type()], min_length=1)
    sections: list[Section] = []
    items: list[Item] = Field(max_length=MAX_ITEMS)

    @model_validator(mode="after")
    def check(self):
        if len(self.item_types) == 1:
            for item in self.items:
                item.type = item.type or self.item_types[0].key
        if problems := list(self.problems()):
            raise ValueError("\n".join(problems))
        return self

    def item_type(self, item: Item) -> ItemType:
        return next(t for t in self.item_types if t.key == item.type)

    def problems(self) -> Iterator[str]:
        yield from repeats("item type", [t.key for t in self.item_types])
        yield from repeats("section", [s.path for s in self.sections])
        yield from repeats("item", [i.key for i in self.items])
        for item_type in self.item_types:
            yield from item_type.problems()

        types = {t.key: {f.key: f for f in t.fields} for t in self.item_types}
        for item in self.items:
            where = f"item '{item.key}'"
            if item.type is None:
                yield f"{where}: needs a 'type', as there are several item types"
                continue
            if item.type not in types:
                yield f"{where}: there is no item type '{item.type}'"
                continue
            fields = types[item.type]
            yield from (f"{where}: there is no field '{key}'" for key in item.values if key not in fields)
            for key, field in fields.items():
                if key not in item.values:
                    if field.required:
                        yield f"{where}: field '{key}' is required"
                elif problem := field.problem_with(item.values[key]):
                    yield f"{where}: field '{key}' {problem}"


def repeats(what: str, keys: list[str]) -> Iterator[str]:
    return (f"{what} '{key}' appears more than once" for key, count in Counter(keys).items() if count > 1)


# API responses


class Waiting(Schema):
    """What there is to study now, and how long until there is more."""

    due: int
    new: int
    next_due_in_days: int | None


class SectionSummary(Schema):
    path: str
    name: str
    question_count: int
    waiting: Waiting
    children: list["SectionSummary"]


class CollectionSummary(Schema):
    key: str
    name: str
    description: str
    question_count: int
    waiting: Waiting
    sections: list[SectionSummary]


class Phrase(Schema):
    """Text in one language, so that it can be read aloud by the right voice."""

    text: str
    lang: str


class Answer(Phrase):
    key: str
    label: str


class Typing(Schema):
    """What is needed to check a typed answer."""

    accepted: list[str]
    case_sensitive: bool
    # Letters that may be hard to type, offered as buttons.
    letters: list[str]


class Question(Schema):
    id: str
    item_key: str
    type: ExerciseType
    label: Phrase | None
    prompt: list[Phrase]
    answers: list[Answer]
    # Empty if there is none.
    hint: list[Phrase]
    explanation: list[Phrase]
    # Only for multiple choice. The right one has the same text as the answer.
    options: list[Phrase] = []
    # Only for typed answers.
    typing: Typing | None = None


class StudySession(Schema):
    title: str
    lang: str
    questions: list[Question]
    # What is left once these are answered.
    waiting: Waiting


class AttemptRequest(Schema):
    # Chosen by the browser, so that sending an answer twice saves it once.
    id: UUID
    # Who gave the answer, as the browser knows it.
    user: UUID | None = None
    collection: str
    question: str
    # One for each part of the answer.
    marks: Annotated[list[Result], Field(min_length=1, max_length=MAX_PARTS)]
    hint_used: bool = False
    # What was typed or chosen. Postgres cannot store null characters.
    response: Annotated[str, Field(max_length=1000), AfterValidator(lambda v: v.replace("\0", ""))] | None = None
    # How long ago the answer was given. Unlike a time, this does not rely on the device's clock being right.
    seconds_ago: Annotated[float, Field(ge=0, le=365 * 86400)] = 0
    duration_ms: Annotated[int, Field(ge=0, le=86_400_000)] | None = None


class Config(Schema):
    batch_size: int
    max_batch_size: int


class Sample(Schema):
    key: str
    name: str
    description: str
    item_count: int
    content: str


class ImportRequest(Schema):
    content: str
    remove_missing: bool = False


class ImportConfirmation(ImportRequest):
    fingerprint: str


class Change(Schema):
    label: str
    before: str
    after: str


class ItemChange(Schema):
    title: str
    changes: list[Change]


class ImportPreview(Schema):
    key: str
    name: str
    is_new: bool
    # What the import would do to items.
    added: list[str]
    changed: list[ItemChange]
    unchanged: int
    # What it would do to everything else, such as sections and item types.
    other_changes: list[str]
    # In the app but not in the file. Removed only if asked.
    missing: list[str]
    # Identifies the state this preview was made from.
    fingerprint: str


class Problems(Schema):
    detail: str
    problems: list[str]
