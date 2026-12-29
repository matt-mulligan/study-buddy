"""The collection file format, and the shapes the API returns."""

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from pydantic.alias_generators import to_camel

PLACEHOLDER = re.compile(r"{{\s*([\w-]+)\s*}}")

Key = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+([-_][a-z0-9]+)*$")]
FieldKey = Annotated[str, StringConstraints(pattern=r"^\w[\w-]*$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SectionPath = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z0-9]+([-_][a-z0-9]+)*(/[a-z0-9]+([-_][a-z0-9]+)*)*$"),
]
ExerciseType = Literal["flip", "choice", "typed"]
Lang = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)*$")]

MAX_PARTS = 6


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

    @model_validator(mode="after")
    def check_choices(self):
        if (self.type == "choice") != bool(self.choices):
            raise ValueError(f"field '{self.key}': 'choices' is needed for, and only for, type 'choice'")
        return self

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
    answer: FieldKey | Annotated[list[FieldKey], Field(min_length=1, max_length=MAX_PARTS)]
    options: dict[str, Any] = {}
    enabled: bool = True

    @property
    def prompt_fields(self) -> list[str]:
        return PLACEHOLDER.findall(self.prompt)

    @property
    def answer_fields(self) -> list[str]:
        return [self.answer] if isinstance(self.answer, str) else self.answer

    @model_validator(mode="after")
    def check_parts(self):
        check_unique(f"template '{self.key}': answer", self.answer_fields)
        if len(self.answer_fields) > 1 and self.type != "flip":
            raise ValueError(f"template '{self.key}': only 'flip' can have several answers")
        return self


class ItemType(Schema):
    key: Key
    name: Text
    fields: list[FieldDef] = Field(min_length=1)
    templates: list[Template] = Field(min_length=1)

    @model_validator(mode="after")
    def check_templates(self):
        check_unique(f"item type '{self.key}' field", [f.key for f in self.fields])
        check_unique(f"item type '{self.key}' template", [t.key for t in self.templates])
        known = {f.key for f in self.fields}
        for template in self.templates:
            used = [*template.prompt_fields, *template.answer_fields]
            if "from" in template.options:
                used.append(template.options["from"])
            for key in used:
                if key not in known:
                    raise ValueError(f"template '{template.key}': there is no field '{key}'")
        return self

    def field(self, key: str) -> FieldDef:
        return next(f for f in self.fields if f.key == key)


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
        ],
        templates=[Template(key="card", type="flip", prompt="{{front}}", answer="back")],
    )


class Collection(Schema):
    version: Literal[1]
    key: Key
    name: Text
    description: str = ""
    lang: Lang = "en"
    item_types: list[ItemType] = Field(default_factory=lambda: [basic_type()], min_length=1)
    sections: list[Section] = []
    items: list[Item]

    @model_validator(mode="after")
    def check_items(self):
        check_unique("item type", [t.key for t in self.item_types])
        check_unique("section", [s.path for s in self.sections])
        check_unique("item", [i.key for i in self.items])
        types = {t.key: t for t in self.item_types}
        for item in self.items:
            if item.type is None:
                if len(types) > 1:
                    raise ValueError(f"item '{item.key}': needs a 'type', as there are several item types")
                item.type = self.item_types[0].key
            if item.type not in types:
                raise ValueError(f"item '{item.key}': there is no item type '{item.type}'")
            fields = {f.key: f for f in types[item.type].fields}
            for key in item.values:
                if key not in fields:
                    raise ValueError(f"item '{item.key}': there is no field '{key}'")
            for key, field in fields.items():
                if key not in item.values:
                    if field.required:
                        raise ValueError(f"item '{item.key}': field '{key}' is required")
                elif problem := field.problem_with(item.values[key]):
                    raise ValueError(f"item '{item.key}': field '{key}' {problem}")
        return self

    def item_type(self, item: Item) -> ItemType:
        return next(t for t in self.item_types if t.key == item.type)


def check_unique(what: str, keys: list[str]) -> None:
    seen: set[str] = set()
    for key in keys:
        if key in seen:
            raise ValueError(f"{what} '{key}' appears more than once")
        seen.add(key)


# API responses


class SectionSummary(Schema):
    path: str
    name: str
    question_count: int
    children: list["SectionSummary"]


class CollectionSummary(Schema):
    key: str
    name: str
    description: str
    question_count: int
    sections: list[SectionSummary]


class Phrase(Schema):
    """Text in one language, so that it can be read aloud by the right voice."""

    text: str
    lang: str


class Answer(Phrase):
    key: str
    label: str


class Question(Schema):
    id: str
    item_key: str
    type: ExerciseType
    label: Phrase | None
    prompt: list[Phrase]
    answers: list[Answer]


class StudySession(Schema):
    title: str
    lang: str
    questions: list[Question]
