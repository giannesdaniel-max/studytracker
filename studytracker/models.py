"""StudyTracker data models."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from studytracker.constants import (
    COURSE_STATUS_PASSED,
    COURSE_STATUS_RETAKE,
    is_course_passed,
    is_course_retake,
)
from studytracker.timeutil import format_decimal, format_short_date


@dataclass(slots=True)
class Course:
    id: int
    name: str
    color_hex: str
    status: str
    created_at: str
    passed_period: str | None = None
    passed_year: int | None = None
    passed_date: str | None = None
    target_period: str | None = None
    target_year: int | None = None
    failed_period: str | None = None
    failed_year: int | None = None
    semester: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def standing_label(self) -> str:
        return format_course_standing(self)


def format_course_standing(
    course: Course,
    *,
    lifetime_hours: float | None = None,
    target_period_hours: float | None = None,
) -> str:
    if is_course_passed(course.status):
        parts = [COURSE_STATUS_PASSED]
        if course.passed_period and course.passed_year:
            parts.append(f"{course.passed_period} {course.passed_year}")
        if course.passed_date:
            parts.append(format_short_date(course.passed_date))
        return " · ".join(parts)
    if is_course_retake(course.status):
        parts = [COURSE_STATUS_RETAKE]
        if course.failed_period and course.failed_year:
            parts.append(f"{course.failed_period} {course.failed_year}")
        if course.target_period and course.target_year:
            parts.append(f"Target {course.target_period} {course.target_year}")
        _append_study_hours(parts, lifetime_hours, target_period_hours)
        return " · ".join(parts)
    if course.target_period and course.target_year:
        parts = [f"Target · {course.target_period} {course.target_year}"]
        _append_study_hours(parts, lifetime_hours, target_period_hours)
        return " · ".join(parts)
    return "Not passed yet"


def _append_study_hours(
    parts: list[str],
    lifetime_hours: float | None,
    target_period_hours: float | None,
) -> None:
    if lifetime_hours is not None:
        parts.append(f"{format_decimal(lifetime_hours)} h studied")
    if (
        target_period_hours is not None
        and target_period_hours > 0
        and (lifetime_hours is None or abs(target_period_hours - lifetime_hours) > 1e-9)
    ):
        parts.append(f"{format_decimal(target_period_hours)} h in sitting")


@dataclass(slots=True)
class Session:
    id: int
    course_id: int
    exam_period: str
    exam_year: int
    study_date: str
    start_time: str
    end_time: str
    duration_hours: float
    difficulty: int
    notes: str
    created_at: str
    course_name: str = ""
    color_hex: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RewardState:
    reward_key: str
    unlocked_at: str | None
    progress: float
    title: str = ""
    description: str = ""
    category: str = ""
    target: float = 0.0
    unlocked: bool = False
    unit: str = ""
    repeatable: bool = False
    times: int = 0
    last_achieved_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DayCourseShare:
    course_id: int
    course_name: str
    color_hex: str
    hours: float
    effort: float


@dataclass(slots=True)
class DaySummary:
    study_date: str
    hours: float
    effort: float
    shade: int
    courses: list[DayCourseShare] = field(default_factory=list)
    sessions: list[Session] = field(default_factory=list)
    study_day_number: int | None = None
