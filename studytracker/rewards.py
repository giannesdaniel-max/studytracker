"""Academic distinctions, progress, and unlocking."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from studytracker.database import Database
from studytracker.models import RewardState, Session
from studytracker.timeutil import format_decimal, format_short_date, now_iso, parse_iso_date


@dataclass(frozen=True, slots=True)
class RewardDef:
    key: str
    title: str
    description: str
    category: str
    target: float


HOUR_MILESTONES = (
    (10, "First Step"),
    (25, "Steady Pace"),
    (50, "Academic Devotion"),
    (100, "Deep Preparation"),
    (200, "Excellence of Effort"),
)

STREAKS = (3, 7, 14)
PERIOD_DAY_MILESTONES = (
    (10, "Bronze Calendar"),
    (20, "Silver Calendar"),
    (30, "Gold Calendar"),
)


def reward_definitions() -> list[RewardDef]:
    defs: list[RewardDef] = []
    for hours, title in HOUR_MILESTONES:
        defs.append(
            RewardDef(
                key=f"hours_total_{hours}",
                title=f"{title} · {hours} h overall",
                description=f"Accumulate {hours} hours of study across the full record.",
                category="Hours",
                target=float(hours),
            )
        )
        defs.append(
            RewardDef(
                key=f"hours_period_{hours}",
                title=f"{title} · {hours} h in period",
                description=f"Accumulate {hours} hours of study in a single examination period.",
                category="Hours",
                target=float(hours),
            )
        )
    for days in STREAKS:
        defs.append(
            RewardDef(
                key=f"streak_{days}",
                title=f"{days}-day continuity",
                description=f"Study on {days} consecutive calendar days.",
                category="Consistency",
                target=float(days),
            )
        )
    for days, title in PERIOD_DAY_MILESTONES:
        defs.append(
            RewardDef(
                key=f"period_days_{days}",
                title=title,
                description=f"{days} active study days in a single examination period.",
                category="Consistency",
                target=float(days),
            )
        )
    defs.extend(
        [
            RewardDef(
                key="deep_session",
                title="Deep Session",
                description="Four or more hours in one day at Hard or Very Hard difficulty.",
                category="Depth",
                target=4.0,
            ),
            RewardDef(
                key="marathon",
                title="Marathon",
                description="Six or more hours of study on a single calendar day.",
                category="Depth",
                target=6.0,
            ),
            RewardDef(
                key="course_mastery",
                title="Course Mastery",
                description="Thirty or more hours devoted to a single course.",
                category="Depth",
                target=30.0,
            ),
            RewardDef(
                key="multi_course_day",
                title="Multi-course Day",
                description="Study two or more courses on the same day.",
                category="Depth",
                target=2.0,
            ),
        ]
    )
    return defs


def _best_streak(dates: list[str]) -> int:
    if not dates:
        return 0
    ordered = sorted({parse_iso_date(d) for d in dates})
    best = 1
    current = 1
    for prev, nxt in zip(ordered, ordered[1:]):
        if nxt == prev + timedelta(days=1):
            current += 1
            best = max(best, current)
        else:
            current = 1
    return best


def _period_key(session: Session) -> tuple[str, int]:
    return session.exam_period, session.exam_year


def compute_progress(sessions: list[Session]) -> dict[str, float]:
    progress: dict[str, float] = {item.key: 0.0 for item in reward_definitions()}
    if not sessions:
        return progress

    total_hours = sum(s.duration_hours for s in sessions)
    for hours, _ in HOUR_MILESTONES:
        progress[f"hours_total_{hours}"] = total_hours

    period_hours: dict[tuple[str, int], float] = defaultdict(float)
    period_days: dict[tuple[str, int], set[str]] = defaultdict(set)
    hours_by_date: dict[str, float] = defaultdict(float)
    hard_hours_by_date: dict[str, float] = defaultdict(float)
    courses_by_date: dict[str, set[int]] = defaultdict(set)
    hours_by_course: dict[int, float] = defaultdict(float)

    for session in sessions:
        key = _period_key(session)
        period_hours[key] += session.duration_hours
        period_days[key].add(session.study_date)
        hours_by_date[session.study_date] += session.duration_hours
        if session.difficulty >= 3:
            hard_hours_by_date[session.study_date] += session.duration_hours
        courses_by_date[session.study_date].add(session.course_id)
        hours_by_course[session.course_id] += session.duration_hours

    best_period_hours = max(period_hours.values()) if period_hours else 0.0
    for hours, _ in HOUR_MILESTONES:
        progress[f"hours_period_{hours}"] = best_period_hours

    streak = float(_best_streak([s.study_date for s in sessions]))
    for days in STREAKS:
        progress[f"streak_{days}"] = streak

    best_period_days = float(max((len(days) for days in period_days.values()), default=0))
    for days, _ in PERIOD_DAY_MILESTONES:
        progress[f"period_days_{days}"] = best_period_days

    progress["deep_session"] = max(hard_hours_by_date.values(), default=0.0)
    progress["marathon"] = max(hours_by_date.values(), default=0.0)
    progress["course_mastery"] = max(hours_by_course.values(), default=0.0)
    progress["multi_course_day"] = float(
        max((len(courses) for courses in courses_by_date.values()), default=0)
    )
    return progress


def evaluate_rewards(db: Database, *, persist: bool = True) -> tuple[list[RewardState], list[RewardState]]:
    """Update progress and return (all distinctions, newly unlocked)."""
    sessions = db.list_sessions()
    progress_map = compute_progress(sessions)
    stored = db.list_reward_rows()
    newly: list[RewardState] = []
    all_states: list[RewardState] = []
    stamp = now_iso()

    for definition in reward_definitions():
        current = float(progress_map.get(definition.key, 0.0))
        previous = stored.get(definition.key, {})
        already = previous.get("unlocked_at")
        unlocked_now = current + 1e-9 >= definition.target
        unlocked_at = already
        if unlocked_now and not already:
            unlocked_at = stamp
        if persist:
            db.upsert_reward(definition.key, unlocked_at if unlocked_now or already else None, current)
        state = RewardState(
            reward_key=definition.key,
            unlocked_at=unlocked_at if (unlocked_now or already) else None,
            progress=current,
            title=definition.title,
            description=definition.description,
            category=definition.category,
            target=definition.target,
            unlocked=bool(unlocked_at),
        )
        all_states.append(state)
        if unlocked_now and not already:
            newly.append(state)
    return all_states, newly


def format_progress_label(state: RewardState) -> str:
    if state.reward_key.startswith("hours_"):
        return f"{format_decimal(state.progress)} / {state.target:.0f} h"
    if state.reward_key.startswith("streak_") or state.reward_key.startswith("period_days_"):
        return f"{int(state.progress)} / {int(state.target)} days"
    if state.reward_key == "multi_course_day":
        return f"{int(state.progress)} / {int(state.target)} courses"
    return f"{format_decimal(state.progress)} / {state.target:.0f}"


def format_unlock_date(unlocked_at: str | None) -> str:
    if not unlocked_at:
        return ""
    return format_short_date(unlocked_at)


def format_completion_line(state: RewardState) -> str:
    stamp = format_unlock_date(state.unlocked_at)
    if stamp:
        return f"Completed · {stamp}"
    return "Completed"


def progress_ratio(state: RewardState) -> float:
    if state.target <= 0:
        return 0.0
    return max(0.0, min(1.0, state.progress / state.target))
