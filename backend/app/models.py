from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, MetaData, String, UniqueConstraint, false, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # Predictable names, so later migrations can refer to them.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        list[str]: ARRAY(String),
        dict[str, Any]: JSONB,
        list[dict[str, Any]]: JSONB,
    }

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Editable:
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


def belongs_to(table: str) -> Mapped[Any]:
    """A link to a row that this one is deleted along with."""
    return mapped_column(ForeignKey(f"{table}.id", ondelete="CASCADE"))


class User(Editable, Base):
    __tablename__ = "users"

    # Both are empty until the owner has set up their account.
    username: Mapped[str | None] = mapped_column(unique=True)
    password_hash: Mapped[str | None]
    is_owner: Mapped[bool] = mapped_column(server_default=false())
    # Goes up to log out every device.
    session_version: Mapped[int] = mapped_column(server_default="1")
    # For a one-time link to choose a new password.
    reset_hash: Mapped[str | None]
    reset_expires: Mapped[datetime | None]


class LoginAttempt(Base):
    """A wrong password or code. Used to slow down guessing, and deleted after a day."""

    __tablename__ = "login_attempts"
    __table_args__ = (Index(None, "address", "created_at"),)

    address: Mapped[str]


class Collection(Editable, Base):
    __tablename__ = "collections"
    __table_args__ = (UniqueConstraint("user_id", "key"),)

    user_id: Mapped[UUID] = belongs_to("users")
    key: Mapped[str]
    name: Mapped[str]
    description: Mapped[str]
    lang: Mapped[str]


class Section(Editable, Base):
    __tablename__ = "sections"
    # Top-level sections have no parent, and their keys must still be unique.
    __table_args__ = (
        UniqueConstraint("collection_id", "parent_id", "key", postgresql_nulls_not_distinct=True),
    )

    collection_id: Mapped[UUID] = belongs_to("collections")
    parent_id: Mapped[UUID | None] = belongs_to("sections")
    key: Mapped[str]
    name: Mapped[str]
    position: Mapped[int]


class ItemType(Editable, Base):
    __tablename__ = "item_types"
    __table_args__ = (UniqueConstraint("collection_id", "key"),)

    collection_id: Mapped[UUID] = belongs_to("collections")
    key: Mapped[str]
    name: Mapped[str]
    fields: Mapped[list[dict[str, Any]]]
    position: Mapped[int]


class Template(Editable, Base):
    __tablename__ = "templates"
    __table_args__ = (UniqueConstraint("item_type_id", "key"),)

    item_type_id: Mapped[UUID] = belongs_to("item_types")
    key: Mapped[str]
    name: Mapped[str | None]
    type: Mapped[str]
    prompt: Mapped[str]
    answer: Mapped[list[str]]
    hint: Mapped[str | None]
    explanation: Mapped[str | None]
    options: Mapped[dict[str, Any]]
    enabled: Mapped[bool]
    position: Mapped[int]


class Item(Editable, Base):
    __tablename__ = "items"
    __table_args__ = (UniqueConstraint("collection_id", "key"),)

    collection_id: Mapped[UUID] = belongs_to("collections")
    item_type_id: Mapped[UUID] = belongs_to("item_types")
    section_id: Mapped[UUID | None] = mapped_column(ForeignKey("sections.id", ondelete="SET NULL"))
    key: Mapped[str]
    values: Mapped[dict[str, Any]]
    tags: Mapped[list[str]]
    position: Mapped[int]


class Progress(Editable, Base):
    """When a question is next due. A question with no row is new."""

    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("item_id", "template_id", "user_id"),)

    user_id: Mapped[UUID] = belongs_to("users")
    item_id: Mapped[UUID] = belongs_to("items")
    # Indexed so that deleting templates stays fast. The constraint above covers items.
    template_id: Mapped[UUID] = mapped_column(ForeignKey("templates.id", ondelete="CASCADE"), index=True)
    stability: Mapped[float]
    difficulty: Mapped[float]
    due: Mapped[datetime]
    last_review: Mapped[datetime]


class Attempt(Base):
    """One answer. Never edited, and only removed by undo."""

    __tablename__ = "attempts"
    __table_args__ = (Index(None, "item_id", "template_id", "answered_at"),)

    user_id: Mapped[UUID] = belongs_to("users")
    item_id: Mapped[UUID] = belongs_to("items")
    template_id: Mapped[UUID] = mapped_column(ForeignKey("templates.id", ondelete="CASCADE"), index=True)
    answered_at: Mapped[datetime]
    result: Mapped[str]
    parts: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    hint_used: Mapped[bool] = mapped_column(server_default=false())
    # What the scheduler was given. Empty for practice that changed nothing.
    rating: Mapped[str | None]
    # The progress before this answer. Empty if the question was new.
    previous: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    response: Mapped[str | None]
    duration_ms: Mapped[int | None]
