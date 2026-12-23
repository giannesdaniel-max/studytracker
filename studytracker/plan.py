"""Group remaining and passed courses for the Plan page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from studytracker.constants import (
    COURSE_STATUS_RETAKE,
    EXAM_PERIODS,
    is_course_passed,
    is_course_retake,
)
from studytracker.models import Course
from studytracker.timeutil import format_decimal, format_short_date

PERIOD_ORDER = {period: index for index, period in enumerate(EXAM_PERIODS, start=1)}
SITTING_END_MONTH = {"Winter": 2, "Spring": 6, "September": 9}

NO_TARGET_KEY = "no-target"
NO_TARGET_LABEL = "No target set"
PASSED_UNRECORDED_KEY = "passed-unrecorded"
PASSED_UNRECORDED_LABEL = "Passed · sitting not recorded"


def sitting_sort_key(period: str, year: int) -> tuple[int, int]:
    return (int(year), PERIOD_ORDER.get(period, 99))


def is_sitting_overdue(period: str, year: int, today: date | None = None) -> bool:
    """A sitting is overdue after its examination month has ended."""
    today = today or date.today()
    if int(year) < today.year:
        return True
    if int(year) > today.year:
        return False
    return today.month > SITTING_END_MONTH.get(period, 12)


def course_count_label(count: int) -> str:
    return "1 course" if count == 1 else f"{count} courses"


def passed_progress_label(courses: Sequence[Course]) -> str:
    total = len(courses)
    passed = sum(1 for course in courses if is_course_passed(course.status))
    noun = "course" if total == 1 else "courses"
    return f"{passed} of {total} {noun} passed"


def remaining_standing_label(course: Course) -> str:
    if is_course_retake(course.status):
        parts = [COURSE_STATUS_RETAKE]
        if course.failed_period and course.failed_year:
            parts.append(f"{course.failed_period} {course.failed_year}")
        return " · ".join(parts)
    return "Not passed yet"


def passed_standing_label(course: Course) -> str:
    if course.passed_period and course.passed_year:
        parts = [f"{course.passed_period} {course.passed_year}"]
        if course.passed_date:
            parts.append(format_short_date(course.passed_date))
        return " · ".join(parts)
    return "Sitting not recorded"


def _hours_for(course: Course, hours_by_id: Mapping[int, float]) -> float:
    return float(hours_by_id.get(course.id, 0.0) or 0.0)


def _sorted_courses(courses: Sequence[Course]) -> list[Course]:
    return sorted(courses, key=lambda course: course.name.casefold())


def remaining_groups(
    courses: Sequence[Course],
    hours_by_id: Mapping[int, float] | None = None,
    *,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Unpassed courses grouped by target sitting, overdue sittings kept visible."""
    hours_by_id = hours_by_id or {}
    today = today or date.today()
    dated: dict[tuple[str, int], list[Course]] = {}
    undated: list[Course] = []
    for course in courses:
        if is_course_passed(course.status):
            continue
        if course.target_period and course.target_year:
            dated.setdefault((course.target_period, int(course.target_year)), []).append(course)
        else:
            undated.append(course)

    groups: list[dict[str, Any]] = []
    for period, year in sorted(dated, key=lambda item: sitting_sort_key(item[0], item[1])):
        members = _sorted_courses(dated[(period, year)])
        hours = round(sum(_hours_for(course, hours_by_id) for course in members), 2)
        overdue = is_sitting_overdue(period, year, today)
        parts = [f"{period} {year}"]
        if overdue:
            parts.append("overdue")
        parts.append(course_count_label(len(members)))
        parts.append(f"{format_decimal(hours)} h studied")
        groups.append(
            {
                "key": f"{period}-{year}",
                "title": " · ".join(parts),
                "period": period,
                "year": year,
                "overdue": overdue,
                "courses": members,
                "hours": hours,
            }
        )
    if undated:
        members = _sorted_courses(undated)
        hours = round(sum(_hours_for(course, hours_by_id) for course in members), 2)
        groups.append(
            {
                "key": NO_TARGET_KEY,
                "title": (
                    f"{NO_TARGET_LABEL} · {course_count_label(len(members))} · "
                    f"{format_decimal(hours)} h studied"
                ),
                "period": None,
                "year": None,
                "overdue": False,
                "courses": members,
                "hours": hours,
            }
        )
    return groups


def passed_groups(courses: Sequence[Course]) -> list[dict[str, Any]]:
    """Passed courses grouped by the sitting they were passed in."""
    dated: dict[tuple[str, int], list[Course]] = {}
    undated: list[Course] = []
    for course in courses:
        if not is_course_passed(course.status):
            continue
        if course.passed_period and course.passed_year:
            dated.setdefault((course.passed_period, int(course.passed_year)), []).append(course)
        else:
            undated.append(course)

    groups: list[dict[str, Any]] = []
    for period, year in sorted(dated, key=lambda item: sitting_sort_key(item[0], item[1])):
        members = _sorted_courses(dated[(period, year)])
        groups.append(
            {
                "key": f"passed-{period}-{year}",
                "title": f"Passed · {period} {year} · {course_count_label(len(members))}",
                "period": period,
                "year": year,
                "courses": members,
            }
        )
    if undated:
        members = _sorted_courses(undated)
        groups.append(
            {
                "key": PASSED_UNRECORDED_KEY,
                "title": f"{PASSED_UNRECORDED_LABEL} · {course_count_label(len(members))}",
                "period": None,
                "year": None,
                "courses": members,
            }
        )
    return groups
