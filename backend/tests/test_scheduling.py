from datetime import UTC, datetime, timedelta
from functools import partial
from zoneinfo import ZoneInfo

import fsrs
import pytest

from app.services import scheduling
from app.services.scheduling import counts, overall_result, review
from app.settings import SetupError, StudySettings, read_settings

SYDNEY = ZoneInfo("Australia/Sydney")
RESULTS = {"r": "right", "p": "partial", "w": "wrong"}


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setattr(scheduling, "study_settings", lambda: StudySettings(timezone=SYDNEY))


@pytest.fixture
def exact(monkeypatch):
    """Gaps normally vary a little, so that questions do not bunch up."""
    monkeypatch.setattr(scheduling.fsrs, "Scheduler", partial(fsrs.Scheduler, enable_fuzzing=False))


def at(*when):
    return datetime(*when, tzinfo=SYDNEY).astimezone(UTC)


def gaps(answers, now=at(2027, 1, 1, 20)):
    """Answers each time it comes due, and gives the days until the next."""
    schedule, found = None, []
    for answer in answers:
        schedule = review(schedule, RESULTS[answer], now)
        found.append(schedule.gap)
        # The same time on a later day, which is not always a multiple of 24 hours.
        now = (now.astimezone(SYDNEY) + timedelta(days=schedule.gap)).astimezone(UTC)
    return found


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        ("rrrrr", [2, 11, 46, 60, 60]),
        ("wrrrrr", [1, 2, 6, 17, 44, 60]),
        ("prrrr", [1, 5, 17, 50, 60]),
        ("rrrpr", [2, 11, 46, 46, 60]),
        ("rrrwrrrr", [2, 11, 46, 1, 5, 12, 28, 60]),
        ("pppp", [1, 1, 1, 1]),
    ],
)
def test_the_gaps_in_the_design_doc(exact, answers, expected):
    assert gaps(answers) == expected


def test_varied_gaps_stay_within_the_rules():
    seen = [gaps("rrrpr") for _ in range(200)]
    assert len({tuple(g) for g in seen}) > 1
    assert all(max(g) <= 60 and g[3] <= g[2] for g in seen)


def test_an_evening_answer_is_due_from_the_next_morning(exact):
    schedule = review(None, "wrong", at(2027, 1, 1, 23, 50))
    assert schedule.due == at(2027, 1, 2)
    assert not counts(schedule, "right", at(2027, 1, 1, 23, 59), False)
    assert counts(schedule, "right", at(2027, 1, 2, 0, 1), False)
    # Even though it is only minutes later, it is a new day's review.
    assert review(schedule, "right", at(2027, 1, 2, 0, 1)).gap == 2


# In 2027, Sydney's clocks go back on 4 April and forward on 3 October.
@pytest.mark.parametrize("start", [at(2027, 4, 3, 23, 30), at(2027, 4, 3, 0, 5), at(2027, 10, 2, 23, 30), at(2027, 10, 2, 0, 5)])
def test_clock_changes_do_not_move_the_day(exact, start):
    assert gaps("rrr", start) == [2, 11, 46]
    due = review(None, "right", start).due.astimezone(SYDNEY)
    assert (due.hour, due.minute) == (0, 0)


def test_only_wrong_counts_in_practice():
    now = at(2027, 1, 1, 9)
    schedule = review(None, "right", now)
    assert not counts(schedule, "right", now, False)
    assert not counts(schedule, "partial", now, False)
    assert counts(schedule, "wrong", now, False)
    assert not counts(schedule, "wrong", now, True)


@pytest.mark.parametrize(
    ("marks", "expected"),
    [(["right"], "right"), (["right", "right"], "right"), (["wrong", "wrong"], "wrong"), (["right", "wrong"], "partial"), (["partial", "partial"], "partial")],
)
def test_overall_result(marks, expected):
    assert overall_result(marks) == expected
    assert overall_result(marks, hint_used=True) == ("partial" if expected == "right" else expected)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('timezone = "Australia/Sidney"', "timezone"),
        ("batch_size = 0", "batch_size"),
        ("max_gap = 60", "max_gap"),
        ("batch_size =", "cannot be read"),
    ],
)
def test_mistakes_in_study_toml_are_named(content, message):
    with pytest.raises(SetupError, match=message):
        read_settings(content)
