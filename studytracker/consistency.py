"""Detect course-field inconsistencies without rewriting stored records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from studytracker.constants import is_course_passed, is_course_retake
from studytracker.models import Course
from studytracker.sittings import (
    format_sitting,
    is_allowed_retake_target,
    is_sitting_overdue,
    retake_targets,
    sitting_for_date,
    sitting_is_after,
    suggested_retake_target,
)


@dataclass(frozen=True, slots=True)
class CourseIssue:
    code: str
    message: str
    action_label: str | None = None
    suggested_status: str | None = None
    suggested_failed_period: str | None = None
    suggested_failed_year: int | None = None
    suggested_target_period: str | None = None
    suggested_target_year: int | None = None
    suggested_passed_period: str | None = None
    suggested_passed_year: int | None = None


def course_issues(course: Course, today: date | None = None) -> list[CourseIssue]:
    today = today or date.today()
    issues: list[CourseIssue] = []
    if is_course_passed(course.status):
        issues.extend(_passed_issues(course))
        return issues
    issues.extend(_overdue_issues(course, today))
    if is_course_retake(course.status):
        issues.extend(_retake_issues(course, today))
    return issues


def _passed_issues(course: Course) -> list[CourseIssue]:
    if not course.passed_date or not course.passed_period or course.passed_year is None:
        return []
    inferred_period, inferred_year = sitting_for_date(course.passed_date)
    if inferred_period == course.passed_period and inferred_year == int(course.passed_year):
        return []
    saved = format_sitting(course.passed_period, course.passed_year)
    inferred = format_sitting(inferred_period, inferred_year)
    return [
        CourseIssue(
            code="passed_date_mismatch",
            message=(
                f"The pass date belongs to {inferred}, but Passed in is {saved}."
            ),
            action_label=f"Use {inferred}",
            suggested_passed_period=inferred_period,
            suggested_passed_year=inferred_year,
        )
    ]


def _overdue_issues(course: Course, today: date) -> list[CourseIssue]:
    if not course.target_period or course.target_year is None:
        return []
    if not is_sitting_overdue(course.target_period, int(course.target_year), today):
        return []
    failed_period = course.target_period
    failed_year = int(course.target_year)
    suggested = suggested_retake_target(failed_period, failed_year, today)
    sitting = format_sitting(failed_period, failed_year)
    if suggested is None:
        message = f"The target sitting {sitting} has ended and the course is still unpassed."
        return [CourseIssue(code="overdue_target", message=message)]
    next_sitting = format_sitting(suggested[0], suggested[1])
    return [
        CourseIssue(
            code="overdue_target",
            message=(
                f"The target sitting {sitting} has ended. Record a retake with "
                f"Not passed in {sitting} and a target of {next_sitting}."
            ),
            action_label="Record as retake",
            suggested_status="Retake",
            suggested_failed_period=failed_period,
            suggested_failed_year=failed_year,
            suggested_target_period=suggested[0],
            suggested_target_year=suggested[1],
        )
    ]


def _retake_issues(course: Course, today: date) -> list[CourseIssue]:
    issues: list[CourseIssue] = []
    if not course.failed_period or course.failed_year is None:
        return issues
    failed = format_sitting(course.failed_period, course.failed_year)
    allowed = retake_targets(course.failed_period, course.failed_year)
    allowed_text = " or ".join(format_sitting(period, year) for period, year in allowed)
    if course.target_period and course.target_year is not None:
        target = format_sitting(course.target_period, course.target_year)
        if not sitting_is_after(
            course.target_period,
            int(course.target_year),
            course.failed_period,
            int(course.failed_year),
        ):
            suggested = suggested_retake_target(course.failed_period, course.failed_year, today)
            issues.append(
                CourseIssue(
                    code="retake_target_not_after_fail",
                    message=(
                        f"The target sitting {target} is not after the unsuccessful "
                        f"sitting {failed}."
                    ),
                    action_label="Use suggested retake" if suggested else None,
                    suggested_target_period=suggested[0] if suggested else None,
                    suggested_target_year=suggested[1] if suggested else None,
                )
            )
        elif not is_allowed_retake_target(
            course.failed_period,
            course.failed_year,
            course.target_period,
            course.target_year,
        ):
            suggested = suggested_retake_target(course.failed_period, course.failed_year, today)
            issues.append(
                CourseIssue(
                    code="retake_target_unusual",
                    message=(
                        f"After {failed}, a retake is usually {allowed_text}. "
                        f"The saved target is {target}."
                    ),
                    action_label="Use suggested retake" if suggested else None,
                    suggested_target_period=suggested[0] if suggested else None,
                    suggested_target_year=suggested[1] if suggested else None,
                )
            )
    return issues
