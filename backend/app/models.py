from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, MetaData, String, UniqueConstraint, func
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


class LoginAttempt(Base):
    """A wrong password. Used to slow down guessing, and deleted after a day."""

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
