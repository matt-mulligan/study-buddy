"""Saves answers and what they do to the schedule."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import Attempt, Collection, Item, Progress, Template
from app.schemas import AttemptRequest
from app.services import library
from app.services.scheduling import RATINGS, Schedule, counts, day_of, overall_result, review, start_of


class UnknownQuestion(Exception):
    pass


class PartsChanged(Exception):
    """The question no longer has the parts that were marked."""


class AnsweredSince(Exception):
    """A later answer built on this one, so it cannot be undone by itself."""


def current_time() -> datetime:
    return datetime.now(UTC)


def load(db: Session, user_id: UUID, collection: str | None = None) -> dict[str, dict[str, Schedule]]:
    """Schedules by collection key and question id. Leaves out questions that are new."""
    query = (
        select(
            Collection.key, Item.key, Template.key,
            Progress.stability, Progress.difficulty, Progress.due, Progress.last_review,
        )
        .join(Item, Item.collection_id == Collection.id)
        .join(Progress, Progress.item_id == Item.id)
        .join(Template, Template.id == Progress.template_id)
        .where(Progress.user_id == user_id, Collection.user_id == user_id)
    )
    if collection:
        query = query.where(Collection.key == collection)
    found: dict[str, dict[str, Schedule]] = defaultdict(dict)
    for collection_key, item_key, template_key, *schedule in db.execute(query):
        found[collection_key][f"{item_key}:{template_key}"] = Schedule(*schedule)
    return found


def add_attempt(db: Session, user_id: UUID, request: AttemptRequest) -> None:
    # One at a time, so two devices cannot both answer a new question or change it during an import.
    library.lock(db, user_id)
    if db.get(Attempt, request.id):
        return

    item_key, _, template_key = request.question.partition(":")
    found = db.execute(
        select(Item.id, Template.id, Template.answer)
        .join(Collection, Collection.id == Item.collection_id)
        .join(Template, Template.item_type_id == Item.item_type_id)
        .where(
            Collection.user_id == user_id,
            Collection.key == request.collection,
            Item.key == item_key,
            Template.key == template_key,
        )
    ).one_or_none()
    if found is None:
        raise UnknownQuestion
    item_id, template_id, parts = found
    if len(parts) != len(request.marks):
        raise PartsChanged
    question = {"user_id": user_id, "item_id": item_id, "template_id": template_id}

    row = db.scalar(select(Progress).filter_by(**question))
    before = Schedule(row.stability, row.difficulty, row.due, row.last_review) if row else None
    now = current_time() - timedelta(seconds=request.seconds_ago)
    if before:
        # An answer can arrive after a later one from another device.
        now = max(now, before.last_review)

    result = overall_result(request.marks, request.hint_used)
    missed_today = db.scalar(
        select(
            exists().where(
                *(getattr(Attempt, name) == value for name, value in question.items()),
                Attempt.rating == "again",
                Attempt.answered_at >= start_of(day_of(now)),
            )
        )
    )
    counted = counts(before, result, now, missed_today)
    if counted:
        after = review(before, result, now)
        if row is None:
            row = Progress(**question)
            db.add(row)
        put(row, after)
    db.add(
        Attempt(
            id=request.id,
            **question,
            answered_at=now,
            result=result,
            parts=dict(zip(parts, request.marks, strict=True)) if len(parts) > 1 else None,
            hint_used=request.hint_used,
            response=request.response,
            rating=RATINGS[result].name.lower() if counted else None,
            previous=pack(before) if counted and before else None,
            duration_ms=request.duration_ms,
        )
    )


def undo_attempt(db: Session, user_id: UUID, attempt_id: UUID) -> None:
    library.lock(db, user_id)
    attempt = db.scalar(select(Attempt).filter_by(id=attempt_id, user_id=user_id))
    if attempt is None:
        return  # Already undone.
    if attempt.rating:
        same_question = (
            Attempt.user_id == user_id,
            Attempt.item_id == attempt.item_id,
            Attempt.template_id == attempt.template_id,
        )
        if db.scalar(select(exists().where(
            *same_question, Attempt.rating.is_not(None), Attempt.created_at > attempt.created_at
        ))):
            raise AnsweredSince
        row = db.scalar(
            select(Progress).filter_by(user_id=user_id, item_id=attempt.item_id, template_id=attempt.template_id)
        )
        if row and attempt.previous:
            put(row, unpack(attempt.previous))
        elif row:
            db.delete(row)
    db.delete(attempt)


def put(row: Progress, schedule: Schedule) -> None:
    row.stability, row.difficulty = schedule.stability, schedule.difficulty
    row.due, row.last_review = schedule.due, schedule.last_review


def pack(schedule: Schedule) -> dict:
    return {
        "stability": schedule.stability,
        "difficulty": schedule.difficulty,
        "due": schedule.due.isoformat(),
        "last_review": schedule.last_review.isoformat(),
    }


def unpack(saved: dict) -> Schedule:
    return Schedule(
        saved["stability"],
        saved["difficulty"],
        datetime.fromisoformat(saved["due"]),
        datetime.fromisoformat(saved["last_review"]),
    )
