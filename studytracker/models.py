"""Μοντέλα δεδομένων StudyTracker."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class Course:
    id: int
    name: str
    color_hex: str
    status: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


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
