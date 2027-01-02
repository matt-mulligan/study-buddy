"""Decides when a question comes back. Works in whole days, in the site's time zone."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

import fsrs

from app.schemas import Result, Waiting
from app.settings import study_settings

RATINGS = {"wrong": fsrs.Rating.Again, "partial": fsrs.Rating.Hard, "right": fsrs.Rating.Good}


@dataclass(frozen=True)
class Schedule:
    stability: float
    difficulty: float
    # The start of the day it is due.
    due: datetime
    last_review: datetime

    @property
    def gap(self) -> int:
        return (day_of(self.due) - day_of(self.last_review)).days


def day_of(moment: datetime) -> date:
    return moment.astimezone(study_settings().timezone).date()


def start_of(day: date) -> datetime:
    return datetime.combine(day, time(), study_settings().timezone).astimezone(UTC)


def overall_result(marks: list[Result], hint_used: bool = False) -> Result:
    result = marks[0] if len(set(marks)) == 1 else "partial"
    # Needing help is not knowing it completely.
    return "partial" if hint_used and result == "right" else result


def counts(before: Schedule | None, result: Result, now: datetime, missed_today: bool) -> bool:
    """Whether an answer sets the schedule. If not, it was only practice."""
    if before is None or before.due <= now:
        return True
    return result == "wrong" and not missed_today


def review(before: Schedule | None, result: Result, now: datetime) -> Schedule:
    today = day_of(now)
    # FSRS counts in blocks of 24 hours, so an evening and the next morning would be the
    # same day to it. Giving it dates instead of times avoids that, and clock changes too.
    card = fsrs.Card(card_id=0)
    if before:
        card = fsrs.Card(
            card_id=0,
            state=fsrs.State.Review,
            stability=before.stability,
            difficulty=before.difficulty,
            last_review=as_utc_midnight(day_of(before.last_review)),
        )
    # No learning steps, as sessions handle repeats within a day.
    scheduler = fsrs.Scheduler(
        learning_steps=(), relearning_steps=(), maximum_interval=study_settings().max_gap_days
    )
    card, _ = scheduler.review_card(card, RATINGS[result], as_utc_midnight(today))

    gap = (card.due.date() - today).days
    if result == "wrong":
        gap = 1
    elif result == "partial" and before:
        # FSRS counts this as a success, but a partial answer should not lengthen the gap.
        gap = min(gap, before.gap)
    return Schedule(card.stability, card.difficulty, start_of(today + timedelta(days=gap)), now)


def as_utc_midnight(day: date) -> datetime:
    return datetime.combine(day, time(), UTC)


def waiting(questions: Iterable[str], progress: Mapping[str, Schedule], now: datetime) -> Waiting:
    due = new = 0
    later: list[datetime] = []
    for question in questions:
        schedule = progress.get(question)
        if schedule is None:
            new += 1
        elif schedule.due <= now:
            due += 1
        else:
            later.append(schedule.due)
    days = (day_of(min(later)) - day_of(now)).days if later else None
    return Waiting(due=due, new=new, next_due_in_days=days)
