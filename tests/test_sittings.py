"""Sitting inference, retake targets, and stored-data consistency."""

from __future__ import annotations

from datetime import date

from studytracker.consistency import course_issues
from studytracker.database import Database
from studytracker.models import Course
from studytracker.sittings import (
    default_target_period_year,
    is_allowed_retake_target,
    next_sitting_for_period,
    period_for_date,
    retake_targets,
    sitting_for_date,
    suggested_retake_target,
    suggested_target_from_semester,
    usual_period_for_semester,
)


def _course(**kwargs) -> Course:
    payload = {
        "id": 1,
        "name": "Course",
        "color_hex": "#3D7A5E",
        "status": "Not passed yet",
        "created_at": "2026-01-01 00:00:00",
    }
    payload.update(kwargs)
    return Course(**payload)


def test_period_for_date_uses_academic_year_when_studying_starts() -> None:
    assert period_for_date(date(2026, 1, 15)) == ("Winter", 2025)
    assert period_for_date(date(2026, 2, 28)) == ("Winter", 2025)
    assert period_for_date("2026-03-01") == ("Spring", 2026)
    assert period_for_date(date(2026, 6, 18)) == ("Spring", 2026)
    assert period_for_date(date(2026, 7, 1)) == ("September", 2026)
    assert period_for_date(date(2026, 9, 12)) == ("September", 2026)
    assert period_for_date(date(2026, 9, 30)) == ("September", 2026)
    assert period_for_date(date(2026, 10, 1)) == ("Winter", 2026)
    assert period_for_date(date(2026, 10, 6)) == ("Winter", 2026)
    assert period_for_date(date(2026, 12, 24)) == ("Winter", 2026)
    assert period_for_date(date(2026, 12, 30)) == ("Winter", 2026)
    assert period_for_date(date(2027, 1, 1)) == ("Winter", 2026)
    assert period_for_date(date(2027, 1, 15)) == ("Winter", 2026)
    assert period_for_date(date(2027, 2, 10)) == ("Winter", 2026)
    assert period_for_date(date(2027, 2, 28)) == ("Winter", 2026)
    assert period_for_date(date(2027, 3, 1)) == ("Spring", 2027)
    assert sitting_for_date(date(2026, 12, 30)) == period_for_date(date(2026, 12, 30))
    assert default_target_period_year(date(2026, 12, 24)) == ("Winter", 2026)
    assert default_target_period_year(date(2027, 1, 1)) == ("Winter", 2026)


def test_retake_targets_follow_september_or_same_period_next_year() -> None:
    assert retake_targets("Winter", 2026) == [("September", 2027), ("Winter", 2027)]
    assert retake_targets("Spring", 2026) == [("September", 2026), ("Spring", 2027)]
    assert retake_targets("September", 2026) == [("September", 2027)]
    assert is_allowed_retake_target("Spring", 2026, "Winter", 2027) is False
    assert is_allowed_retake_target("Spring", 2026, "Spring", 2027) is True


def test_suggested_retake_prefers_soonest_open_sitting() -> None:
    assert suggested_retake_target("Winter", 2026, date(2026, 3, 10)) == ("September", 2027)
    assert suggested_retake_target("Winter", 2026, date(2026, 12, 24)) == ("September", 2027)
    assert suggested_retake_target("Winter", 2026, date(2027, 3, 1)) == ("September", 2027)
    assert suggested_retake_target("Spring", 2026, date(2026, 7, 2)) == ("September", 2026)
    assert suggested_retake_target("Spring", 2026, date(2026, 12, 24)) == ("Spring", 2027)
    assert suggested_retake_target("September", 2026, date(2026, 12, 24)) == ("September", 2027)


def test_semester_suggests_usual_sitting_without_forcing_it() -> None:
    assert usual_period_for_semester(5) == "Winter"
    assert usual_period_for_semester(6) == "Spring"
    assert usual_period_for_semester(None) is None
    assert suggested_target_from_semester(5, date(2026, 12, 24)) == ("Winter", 2026)
    assert suggested_target_from_semester(6, date(2026, 12, 24)) == ("Spring", 2027)
    assert next_sitting_for_period("Spring", date(2026, 4, 1)) == ("Spring", 2026)
    assert next_sitting_for_period("Winter", date(2027, 1, 15)) == ("Winter", 2026)


def test_overdue_target_is_reported_without_rewriting(db: Database) -> None:
    course = db.add_course(
        "Process Control",
        "#C06E34",
        "Not passed yet",
        target_period="September",
        target_year=2026,
    )
    issues = course_issues(course, date(2026, 12, 24))
    assert issues[0].code == "overdue_target"
    assert issues[0].suggested_status == "Retake"
    assert issues[0].suggested_failed_period == "September"
    assert issues[0].suggested_failed_year == 2026
    assert issues[0].suggested_target_period == "September"
    assert issues[0].suggested_target_year == 2027
    stored = db.get_course(course.id)
    assert stored is not None
    assert stored.status == "Not passed yet"
    assert stored.target_period == "September"
    assert stored.failed_period is None


def test_unusual_retake_target_and_passed_date_mismatch_are_reported() -> None:
    retake = _course(
        status="Retake",
        failed_period="Spring",
        failed_year=2026,
        target_period="Winter",
        target_year=2027,
    )
    issues = course_issues(retake, date(2026, 12, 24))
    assert issues[0].code == "retake_target_unusual"
    assert issues[0].suggested_target_period == "Spring"
    assert issues[0].suggested_target_year == 2027

    passed = _course(
        status="Passed",
        passed_period="Winter",
        passed_year=2026,
        passed_date="2026-06-18",
    )
    mismatch = course_issues(passed, date(2026, 12, 24))
    assert mismatch[0].code == "passed_date_mismatch"
    assert mismatch[0].suggested_passed_period == "Spring"
    assert mismatch[0].suggested_passed_year == 2026
