"""Unlocking of academic distinctions."""

from __future__ import annotations

from studytracker.database import Database
from studytracker.models import Course, RewardState, Session
from studytracker.rewards import (
    COURSE_HOUR_MILESTONES,
    COURSE_PASS_MILESTONES,
    HOUR_MILESTONES,
    compute_progress,
    evaluate_rewards,
    format_completion_line,
    compute_repeats,
    format_progress_label,
    format_remaining_label,
    format_repeat_badge,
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
    assert 60 <= len(defs) <= 80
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
        "hours_total_750",
        "hours_total_1000",
        "return_gap_7",
        "early_study",
        "late_study",
        "courses_passed_1",
        "courses_passed_15",
        "courses_passed_40",
        "course_hours_20",
        "course_hours_75",
        "course_hours_100",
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


def test_repeatable_rewards_count_separate_occurrences(db: Database) -> None:
    first = db.add_course("Thermodynamics", "#8F3D4C")
    second = db.add_course("Organic Chemistry", "#3B628F")
    # Two separate 3-day streaks, two marathon days, two multi-course days,
    # and two returns after a week-long gap.
    for day in ("2026-10-01", "2026-10-02", "2026-10-03"):
        db.add_session(first.id, "Winter", 2026, day, "09:00", "15:00", 3)
        db.add_session(second.id, "Winter", 2026, day, "16:00", "18:00", 2)
    db.add_session(first.id, "Winter", 2026, "2026-10-12", "07:00", "09:00", 2)
    db.add_session(first.id, "Winter", 2026, "2026-10-13", "09:00", "11:00", 2)
    db.add_session(first.id, "Winter", 2026, "2026-10-14", "09:00", "11:00", 2)
    db.add_session(first.id, "Winter", 2026, "2026-10-23", "21:00", "23:00", 2)

    repeats = compute_repeats(db.list_sessions(), db.list_courses())
    assert repeats["streak_3"][0] == 2
    assert repeats["marathon"][0] == 3
    assert repeats["deep_session"][0] == 3
    assert repeats["multi_course_day"][0] == 3
    assert repeats["return_gap_7"][0] == 2
    assert repeats["early_study"][0] == 1
    assert repeats["late_study"][0] == 1

    states, _ = evaluate_rewards(db, persist=True)
    streak = next(state for state in states if state.reward_key == "streak_3")
    hours = next(state for state in states if state.reward_key == "hours_total_10")
    assert streak.repeatable
    assert streak.times == 2
    assert format_repeat_badge(streak) == "×2"
    assert not hours.repeatable
    assert format_repeat_badge(hours) == ""
    assert hours.unlocked
    assert "Last achieved" in format_completion_line(streak)


def test_morning_reading_groups_and_passed_course_repeats(db: Database) -> None:
    course = db.add_course("Thermodynamics", "#8F3D4C")
    for day in ("2026-11-01", "2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06"):
        db.add_session(course.id, "Winter", 2026, day, "07:00", "08:00", 1)
    db.update_course(course.id, status="Passed", passed_period="Winter", passed_year=2026, passed_date="2026-11-20")
    other = db.add_course("Organic Chemistry", "#3B628F", "Passed", passed_period="Spring", passed_year=2026)
    repeats = compute_repeats(db.list_sessions(), db.list_courses())
    assert repeats["early_study"][0] == 6
    assert repeats["early_study_5"][0] == 1
    assert repeats["courses_passed_1"][0] == 2
    states, _ = evaluate_rewards(db, persist=True)
    morning = next(state for state in states if state.reward_key == "early_study")
    assert format_repeat_badge(morning) == "×6"
    passed = next(state for state in states if state.reward_key == "courses_passed_1")
    assert passed.times == 2
    assert other.status == "Passed"


def _session(*, hours: float, course_id: int = 1, study_date: str = "2026-12-01") -> Session:
    return Session(
        id=1,
        course_id=course_id,
        exam_period="Winter",
        exam_year=2026,
        study_date=study_date,
        start_time="09:00",
        end_time="17:00",
        duration_hours=hours,
        difficulty=2,
        notes="",
        created_at="2026-12-01 09:00:00",
    )


def _passed_course(course_id: int) -> Course:
    return Course(
        id=course_id,
        name=f"Course {course_id}",
        color_hex="#8F3D4C",
        status="Passed",
        created_at="2026-01-01 00:00:00",
        passed_period="Winter",
        passed_year=2026,
        passed_date="2026-12-01",
    )


def test_higher_tier_milestones_are_in_the_catalogue() -> None:
    hour_targets = {hours for hours, _ in HOUR_MILESTONES}
    course_hour_targets = {hours for hours, _ in COURSE_HOUR_MILESTONES}
    pass_targets = {count for count, _ in COURSE_PASS_MILESTONES}
    assert {750, 1000} <= hour_targets
    assert {75, 100} <= course_hour_targets
    assert {15, 20, 30, 40} <= pass_targets
    titles = {title for _, title in HOUR_MILESTONES}
    assert "Protracted Application" in titles
    assert "Capstone Effort" in titles
    defs = {item.key: item for item in reward_definitions()}
    assert defs["hours_total_750"].title == "Protracted Application · 750 h overall"
    assert defs["course_hours_100"].title == "Course Culmination · 100 h"
    assert defs["courses_passed_15"].repeatable
    assert defs["courses_passed_40"].target == 40.0


def test_higher_tier_progress_and_repeat_counts() -> None:
    sessions = [_session(hours=750.0)]
    progress = compute_progress(sessions)
    assert progress["hours_total_750"] == 750.0
    assert progress["hours_total_1000"] == 750.0
    thousand = compute_progress([_session(hours=1000.0)])
    assert thousand["hours_total_1000"] == 1000.0

    course_progress = compute_progress([_session(hours=80.0)])
    assert course_progress["course_hours_75"] == 80.0
    assert course_progress["course_hours_100"] == 80.0

    courses = [_passed_course(index) for index in range(1, 31)]
    pass_progress = compute_progress([], courses)
    repeats = compute_repeats([], courses)
    assert pass_progress["courses_passed_15"] == 30.0
    assert pass_progress["courses_passed_30"] == 30.0
    assert pass_progress["courses_passed_40"] == 30.0
    assert repeats["courses_passed_15"][0] == 2
    assert repeats["courses_passed_30"][0] == 1
    assert repeats["courses_passed_40"][0] == 0


def test_existing_earned_hour_reward_stays_single(db: Database) -> None:
    db.upsert_reward("hours_total_10", "2026-11-02 09:00:00", 12.0)
    course = db.add_course("Thermodynamics", "#8F3D4C")
    db.add_session(course.id, "Winter", 2026, "2026-12-01", "09:00", "12:00", 2)
    states, _ = evaluate_rewards(db, persist=True)
    hours = next(state for state in states if state.reward_key == "hours_total_10")
    assert hours.unlocked_at == "2026-11-02 09:00:00"
    assert hours.times == 1
    assert format_repeat_badge(hours) == ""
