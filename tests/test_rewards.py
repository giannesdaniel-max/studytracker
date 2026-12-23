"""Unlocking of academic distinctions."""

from __future__ import annotations

from studytracker.database import Database
from studytracker.models import RewardState
from studytracker.rewards import (
    compute_progress,
    evaluate_rewards,
    format_completion_line,
    format_progress_label,
)


def test_rewards_unlock_from_logged_sessions(db: Database) -> None:
    a = db.add_course("Transport Phenomena II", "#3D7A5E")
    b = db.add_course("Thermodynamics", "#8F3D4C")
    # 10 hours overall across three consecutive days, including a multi-course day.
    db.add_session(a.id, "Winter", 2026, "2026-12-01", "08:00", "12:00", 4)
    db.add_session(b.id, "Winter", 2026, "2026-12-01", "16:00", "18:00", 3)
    db.add_session(a.id, "Winter", 2026, "2026-12-02", "09:00", "12:00", 2)
    db.add_session(a.id, "Winter", 2026, "2026-12-03", "09:00", "10:00", 1)

    states, newly = evaluate_rewards(db, persist=True)
    unlocked = {state.reward_key for state in states if state.unlocked}
    new_keys = {state.reward_key for state in newly}
    assert "hours_total_10" in unlocked
    assert "hours_period_10" in unlocked
    assert "streak_3" in unlocked
    assert "deep_session" in unlocked
    assert "marathon" in unlocked
    assert "multi_course_day" in unlocked
    assert "hours_total_10" in new_keys

    _, newly_again = evaluate_rewards(db, persist=True)
    assert newly_again == []


def test_progress_without_sessions_is_zero(db: Database) -> None:
    progress = compute_progress([])
    assert all(value == 0.0 for value in progress.values())
    states, newly = evaluate_rewards(db, persist=True)
    assert newly == []
    assert all(not state.unlocked for state in states)


def test_course_mastery_threshold(db: Database) -> None:
    course = db.add_course("Organic Chemistry", "#3B628F")
    for day in range(1, 16):
        db.add_session(
            course.id,
            "Winter",
            2026,
            f"2026-11-{day:02d}",
            "09:00",
            "11:00",
            2,
        )
    states, _ = evaluate_rewards(db, persist=True)
    mastery = next(state for state in states if state.reward_key == "course_mastery")
    assert mastery.progress == 30.0
    assert mastery.unlocked


def test_progress_and_completion_use_english_formatting() -> None:
    locked = RewardState(
        reward_key="hours_total_10",
        unlocked_at=None,
        progress=321.0,
        title="First Step · 10 h overall",
        description="",
        category="Hours",
        target=10.0,
        unlocked=False,
    )
    assert format_progress_label(locked) == "321.0 / 10 h"
    unlocked = RewardState(
        reward_key="hours_total_10",
        unlocked_at="2026-12-23 11:58:49",
        progress=321.0,
        title="First Step · 10 h overall",
        description="",
        category="Hours",
        target=10.0,
        unlocked=True,
    )
    assert format_completion_line(unlocked) == "Completed · 23 Dec 2026"
