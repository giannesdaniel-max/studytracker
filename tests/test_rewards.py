"""Unlocking of academic distinctions."""

from __future__ import annotations

from studytracker.database import Database
from studytracker.models import RewardState
from studytracker.rewards import (
    compute_progress,
    evaluate_rewards,
    format_completion_line,
    format_progress_label,
    format_remaining_label,
    next_unearned_rewards,
    reward_definitions,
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
    locked.unit = "hours"
    assert format_progress_label(locked) == "321.0 / 10 h · 0.0 h to go"
    remaining = RewardState(
        reward_key="hours_total_10",
        unlocked_at=None,
        progress=7.0,
        title="First Step · 10 h overall",
        description="",
        category="Hours",
        target=10.0,
        unlocked=False,
        unit="hours",
    )
    assert format_remaining_label(remaining) == "3.0 h to go"
    assert format_progress_label(remaining) == "7.0 / 10 h · 3.0 h to go"
    unlocked = RewardState(
        reward_key="hours_total_10",
        unlocked_at="2026-12-23 11:58:49",
        progress=321.0,
        title="First Step · 10 h overall",
        description="",
        category="Hours",
        target=10.0,
        unlocked=True,
        unit="hours",
    )
    assert format_completion_line(unlocked) == "Completed · 23 Dec 2026"


def test_reward_catalogue_is_broad_and_keeps_legacy_keys() -> None:
    defs = reward_definitions()
    keys = {item.key for item in defs}
    categories = {item.category for item in defs}
    assert 50 <= len(defs) <= 60
    assert categories == {"Hours", "Consistency", "Depth", "Courses"}
    for key in (
        "hours_total_10",
        "hours_total_25",
        "hours_total_50",
        "hours_total_100",
        "hours_total_200",
        "hours_period_10",
        "hours_period_25",
        "hours_period_50",
        "hours_period_100",
        "hours_period_200",
        "streak_3",
        "streak_7",
        "streak_14",
        "period_days_10",
        "period_days_20",
        "period_days_30",
        "deep_session",
        "marathon",
        "course_mastery",
        "multi_course_day",
        "hours_total_5",
        "hours_total_500",
        "return_gap_7",
        "early_study",
        "late_study",
        "courses_passed_1",
        "course_hours_20",
        "courses_studied_5",
    ):
        assert key in keys
    titles = " ".join(item.title for item in defs)
    assert all(ord(char) < 0x1F300 for char in titles)


def test_existing_earned_reward_stays_earned_after_new_catalogue(db: Database) -> None:
    db.upsert_reward("hours_total_10", "2026-11-02 09:00:00", 12.0)
    states, newly = evaluate_rewards(db, persist=True)
    earned = next(state for state in states if state.reward_key == "hours_total_10")
    assert earned.unlocked
    assert earned.unlocked_at == "2026-11-02 09:00:00"
    assert "hours_total_10" not in {state.reward_key for state in newly}


def test_course_and_return_rewards_unlock(db: Database) -> None:
    first = db.add_course("Thermodynamics", "#8F3D4C", "Passed", passed_period="Spring", passed_year=2026)
    second = db.add_course("Organic Chemistry", "#3B628F")
    db.add_session(first.id, "Spring", 2026, "2026-05-01", "07:00", "10:00", 3)
    db.add_session(second.id, "Winter", 2026, "2026-05-20", "21:00", "23:00", 2)
    states, _ = evaluate_rewards(db, persist=True)
    unlocked = {state.reward_key for state in states if state.unlocked}
    assert "courses_passed_1" in unlocked
    assert "early_study" in unlocked
    assert "late_study" in unlocked
    assert "long_session_3" in unlocked
    assert "return_gap_7" in unlocked
    locked = [state for state in states if not state.unlocked]
    assert locked
    assert all("to go" in format_progress_label(state) for state in locked)
    upcoming = next_unearned_rewards(states, 3)
    assert len(upcoming) == 3
