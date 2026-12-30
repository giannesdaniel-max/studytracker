"""Plan grouping for remaining sittings and passed progress."""

from __future__ import annotations

from datetime import date

from studytracker.database import Database
from studytracker.models import Course
from studytracker.plan import (
    is_sitting_overdue,
    passed_groups,
    passed_progress_label,
    remaining_groups,
    remaining_standing_label,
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


def test_remaining_groups_order_overdue_and_missing_targets() -> None:
    courses = [
        _course(id=1, name="Heat Transfer", target_period="Winter", target_year=2027),
        _course(id=2, name="Process Control", target_period="September", target_year=2026),
        _course(
            id=3,
            name="Organic Chemistry",
            status="Retake",
            target_period="Winter",
            target_year=2027,
            failed_period="Spring",
            failed_year=2026,
        ),
        _course(id=4, name="Materials Science"),
        _course(
            id=5,
            name="Physical Separations",
            status="Passed",
            passed_period="Spring",
            passed_year=2026,
        ),
    ]
    hours = {1: 20.0, 2: 8.5, 3: 12.0, 4: 3.0, 5: 40.0}
    groups = remaining_groups(courses, hours, today=date(2026, 12, 23))
    assert [group["title"] for group in groups] == [
        "September 2026 · overdue · 1 course · 8.5 h studied",
        "Winter 2027 · 2 courses · 32.0 h studied",
        "No target set · 1 course · 3.0 h studied",
    ]
    winter = groups[1]["courses"]
    assert [course.name for course in winter] == ["Heat Transfer", "Organic Chemistry"]
    assert remaining_standing_label(winter[1]) == "Retake · Spring 2026"


def test_passed_groups_and_progress_label() -> None:
    courses = [
        _course(id=1, name="Physical Separations", status="Passed", passed_period="Spring", passed_year=2026),
        _course(id=2, name="Numerical Methods", status="Passed", passed_period="September", passed_year=2026),
        _course(id=3, name="General Chemistry", status="Passed"),
        _course(id=4, name="Thermodynamics"),
    ]
    groups = passed_groups(courses)
    assert [group["title"] for group in groups] == [
        "Passed · Spring 2026 · 1 course",
        "Passed · September 2026 · 1 course",
        "Passed · sitting not recorded · 1 course",
    ]
    assert passed_progress_label(courses) == "3 of 4 courses passed"


def test_sitting_overdue_after_exam_month() -> None:
    assert is_sitting_overdue("September", 2026, date(2026, 12, 23))
    assert not is_sitting_overdue("Winter", 2026, date(2026, 12, 23))
    assert not is_sitting_overdue("Winter", 2026, date(2027, 1, 15))
    assert not is_sitting_overdue("Winter", 2026, date(2027, 2, 28))
    assert is_sitting_overdue("Winter", 2026, date(2027, 3, 1))
    assert not is_sitting_overdue("September", 2026, date(2026, 9, 30))
    assert is_sitting_overdue("Winter", 2025, date(2026, 3, 1))


def test_plan_groups_from_database(db: Database) -> None:
    thermo = db.add_course(
        "Thermodynamics",
        "#8F3D4C",
        "Not passed yet",
        target_period="Winter",
        target_year=2027,
        semester=4,
    )
    db.add_session(thermo.id, "Winter", 2026, "2026-10-06", "09:00", "12:00", 2, "Rankine")
    db.add_course(
        "Organic Chemistry",
        "#3B628F",
        "Retake",
        target_period="Winter",
        target_year=2027,
        failed_period="Spring",
        failed_year=2026,
        semester=3,
    )
    db.add_course("Materials Science", "#9A4C78", "Not passed yet", semester=4)
    db.add_course(
        "Physical Separations",
        "#724D82",
        "Passed",
        passed_period="Spring",
        passed_year=2026,
        semester=7,
    )
    courses = db.list_courses()
    hours = {course.id: db.course_hours(course.id) for course in courses}
    remaining = remaining_groups(courses, hours, today=date(2026, 12, 23))
    assert remaining[0]["title"] == "Winter 2027 · 2 courses · 3.0 h studied"
    assert remaining[1]["title"] == "No target set · 1 course · 0.0 h studied"
    assert passed_progress_label(courses) == "1 of 4 courses passed"
