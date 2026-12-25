"""Academic distinctions, progress, and unlocking."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from studytracker.constants import is_course_passed
from studytracker.database import Database
from studytracker.models import Course, RewardState, Session
from studytracker.timeutil import format_decimal, format_short_date, now_iso, parse_iso_date

EARLY_START = "08:00"
LATE_START = "21:00"


@dataclass(frozen=True, slots=True)
class RewardDef:
    key: str
    title: str
    description: str
    category: str
    target: float
    unit: str
    repeatable: bool = False


HOUR_MILESTONES = (
    (5, "First Sitting"),
    (10, "First Step"),
    (15, "Early Measure"),
    (25, "Steady Pace"),
    (35, "Continued Application"),
    (50, "Academic Devotion"),
    (75, "Sustained Labour"),
    (100, "Deep Preparation"),
    (150, "Extended Study"),
    (200, "Excellence of Effort"),
    (250, "Long Preparation"),
    (300, "Enduring Application"),
    (400, "Distinguished Labour"),
    (500, "Magisterial Effort"),
    (750, "Protracted Application"),
    (1000, "Capstone Effort"),
)

PERIOD_HOUR_MILESTONES = (
    (10, "First Step"),
    (25, "Steady Pace"),
    (50, "Academic Devotion"),
    (75, "Sustained Labour"),
    (100, "Deep Preparation"),
    (200, "Excellence of Effort"),
)

STREAKS = (3, 7, 14, 21, 30, 45, 60)
PERIOD_DAY_MILESTONES = (
    (5, "Opening Calendar"),
    (10, "Bronze Calendar"),
    (20, "Silver Calendar"),
    (30, "Gold Calendar"),
    (40, "Full Calendar"),
    (50, "Complete Calendar"),
)
RETURN_GAPS = (
    (7, "Return after a Week"),
    (14, "Return after a Fortnight"),
    (21, "Return after Three Weeks"),
)
COURSE_PASS_MILESTONES = (
    (1, "First Examination"),
    (3, "Three Examinations"),
    (5, "Five Examinations"),
    (10, "Ten Examinations"),
    (15, "Fifteen Examinations"),
    (20, "Twenty Examinations"),
    (30, "Thirty Examinations"),
    (40, "Forty Examinations"),
)
COURSE_HOUR_MILESTONES = (
    (10, "Course Opening"),
    (20, "Course Foundation"),
    (40, "Course Command"),
    (50, "Course Distinction"),
    (75, "Course Authority"),
    (100, "Course Culmination"),
)
COURSES_STUDIED_MILESTONES = (
    (3, "Three Courses"),
    (5, "Five Courses"),
    (8, "Eight Courses"),
    (12, "Twelve Courses"),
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
                unit="hours",
            )
        )
    for hours, title in PERIOD_HOUR_MILESTONES:
        defs.append(
            RewardDef(
                key=f"hours_period_{hours}",
                title=f"{title} · {hours} h in period",
                description=f"Accumulate {hours} hours of study in a single examination period.",
                category="Hours",
                target=float(hours),
                unit="hours",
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
                unit="days",
                repeatable=True,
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
                unit="days",
            )
        )
    for days, title in RETURN_GAPS:
        defs.append(
            RewardDef(
                key=f"return_gap_{days}",
                title=title,
                description=f"Resume study after a gap of {days} or more days.",
                category="Consistency",
                target=float(days),
                unit="days",
                repeatable=True,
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
                unit="hours",
                repeatable=True,
            ),
            RewardDef(
                key="marathon",
                title="Marathon",
                description="Six or more hours of study on a single calendar day.",
                category="Depth",
                target=6.0,
                unit="hours",
                repeatable=True,
            ),
            RewardDef(
                key="long_day",
                title="Long Sitting",
                description="Eight or more hours of study on a single calendar day.",
                category="Depth",
                target=8.0,
                unit="hours",
                repeatable=True,
            ),
            RewardDef(
                key="long_session_3",
                title="Three-hour Sitting",
                description="Complete a single session of three or more hours.",
                category="Depth",
                target=3.0,
                unit="hours",
                repeatable=True,
            ),
            RewardDef(
                key="long_session_4",
                title="Four-hour Sitting",
                description="Complete a single session of four or more hours.",
                category="Depth",
                target=4.0,
                unit="hours",
                repeatable=True,
            ),
            RewardDef(
                key="course_mastery",
                title="Course Mastery",
                description="Thirty or more hours devoted to a single course.",
                category="Depth",
                target=30.0,
                unit="hours",
            ),
            RewardDef(
                key="multi_course_day",
                title="Multi-course Day",
                description="Study two or more courses on the same day.",
                category="Depth",
                target=2.0,
                unit="courses",
                repeatable=True,
            ),
            RewardDef(
                key="triple_course_day",
                title="Three-course Day",
                description="Study three or more courses on the same day.",
                category="Depth",
                target=3.0,
                unit="courses",
                repeatable=True,
            ),
            RewardDef(
                key="early_study",
                title="Morning Reading",
                description="Begin a session before 08:00.",
                category="Depth",
                target=1.0,
                unit="sessions",
                repeatable=True,
            ),
            RewardDef(
                key="early_study_5",
                title="Five Morning Readings",
                description="Begin five sessions before 08:00.",
                category="Depth",
                target=5.0,
                unit="sessions",
                repeatable=True,
            ),
            RewardDef(
                key="late_study",
                title="Evening Reading",
                description="Begin a session at 21:00 or later.",
                category="Depth",
                target=1.0,
                unit="sessions",
                repeatable=True,
            ),
            RewardDef(
                key="late_study_5",
                title="Five Evening Readings",
                description="Begin five sessions at 21:00 or later.",
                category="Depth",
                target=5.0,
                unit="sessions",
                repeatable=True,
            ),
        ]
    )
    for count, title in COURSE_PASS_MILESTONES:
        noun = "course" if count == 1 else "courses"
        defs.append(
            RewardDef(
                key=f"courses_passed_{count}",
                title=title,
                description=f"Record {count} {noun} as passed.",
                category="Courses",
                target=float(count),
                unit="courses",
                repeatable=True,
            )
        )
    for hours, title in COURSE_HOUR_MILESTONES:
        defs.append(
            RewardDef(
                key=f"course_hours_{hours}",
                title=f"{title} · {hours} h",
                description=f"Devote {hours} hours of study to a single course.",
                category="Courses",
                target=float(hours),
                unit="hours",
            )
        )
    for count, title in COURSES_STUDIED_MILESTONES:
        defs.append(
            RewardDef(
                key=f"courses_studied_{count}",
                title=title,
                description=f"Study {count} different courses.",
                category="Courses",
                target=float(count),
                unit="courses",
            )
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


def _longest_return_gap(dates: list[str]) -> int:
    ordered = sorted({parse_iso_date(d) for d in dates})
    best = 0
    for prev, nxt in zip(ordered, ordered[1:]):
        best = max(best, (nxt - prev).days)
    return best


def _streak_runs(dates: list[str]) -> list[tuple[str, int]]:
    ordered = sorted({parse_iso_date(d) for d in dates})
    if not ordered:
        return []
    runs: list[tuple[str, int]] = []
    length = 1
    for prev, nxt in zip(ordered, ordered[1:]):
        if nxt == prev + timedelta(days=1):
            length += 1
        else:
            runs.append((prev.isoformat(), length))
            length = 1
    runs.append((ordered[-1].isoformat(), length))
    return runs


def _count_and_last(dates: list[str]) -> tuple[int, str | None]:
    if not dates:
        return 0, None
    ordered = sorted(dates)
    return len(ordered), ordered[-1]


def compute_repeats(
    sessions: list[Session],
    courses: list[Course] | None = None,
) -> dict[str, tuple[int, str | None]]:
    repeats: dict[str, tuple[int, str | None]] = {
        item.key: (0, None) for item in reward_definitions() if item.repeatable
    }
    courses = courses or []
    passed = [course for course in courses if is_course_passed(course.status)]
    passed_dates = sorted(course.passed_date for course in passed if course.passed_date)
    passed_count = len(passed)
    last_passed = passed_dates[-1] if passed_dates else None
    for count, _ in COURSE_PASS_MILESTONES:
        times = passed_count // count
        repeats[f"courses_passed_{count}"] = (times, last_passed if times else None)

    if not sessions:
        return repeats

    hours_by_date: dict[str, float] = defaultdict(float)
    hard_hours_by_date: dict[str, float] = defaultdict(float)
    courses_by_date: dict[str, set[int]] = defaultdict(set)
    early_dates: list[str] = []
    late_dates: list[str] = []
    long_session_3: list[str] = []
    long_session_4: list[str] = []

    for session in sessions:
        hours_by_date[session.study_date] += session.duration_hours
        if session.difficulty >= 3:
            hard_hours_by_date[session.study_date] += session.duration_hours
        courses_by_date[session.study_date].add(session.course_id)
        if session.start_time < EARLY_START:
            early_dates.append(session.study_date)
        if session.start_time >= LATE_START:
            late_dates.append(session.study_date)
        if session.duration_hours + 1e-9 >= 3.0:
            long_session_3.append(session.study_date)
        if session.duration_hours + 1e-9 >= 4.0:
            long_session_4.append(session.study_date)

    dates = [session.study_date for session in sessions]
    runs = _streak_runs(dates)
    for days in STREAKS:
        qualifying = [end for end, length in runs if length >= days]
        repeats[f"streak_{days}"] = _count_and_last(qualifying)

    ordered_dates = sorted({parse_iso_date(d) for d in dates})
    for days, _ in RETURN_GAPS:
        returns = [
            nxt.isoformat()
            for prev, nxt in zip(ordered_dates, ordered_dates[1:])
            if (nxt - prev).days >= days
        ]
        repeats[f"return_gap_{days}"] = _count_and_last(returns)

    repeats["deep_session"] = _count_and_last(
        [day for day, hours in hard_hours_by_date.items() if hours + 1e-9 >= 4.0]
    )
    repeats["marathon"] = _count_and_last(
        [day for day, hours in hours_by_date.items() if hours + 1e-9 >= 6.0]
    )
    repeats["long_day"] = _count_and_last(
        [day for day, hours in hours_by_date.items() if hours + 1e-9 >= 8.0]
    )
    repeats["long_session_3"] = _count_and_last(long_session_3)
    repeats["long_session_4"] = _count_and_last(long_session_4)
    repeats["multi_course_day"] = _count_and_last(
        [day for day, course_ids in courses_by_date.items() if len(course_ids) >= 2]
    )
    repeats["triple_course_day"] = _count_and_last(
        [day for day, course_ids in courses_by_date.items() if len(course_ids) >= 3]
    )
    early_dates.sort()
    late_dates.sort()
    repeats["early_study"] = _count_and_last(early_dates)
    repeats["late_study"] = _count_and_last(late_dates)
    early_groups = len(early_dates) // 5
    late_groups = len(late_dates) // 5
    repeats["early_study_5"] = (
        early_groups,
        early_dates[early_groups * 5 - 1] if early_groups else None,
    )
    repeats["late_study_5"] = (
        late_groups,
        late_dates[late_groups * 5 - 1] if late_groups else None,
    )
    return repeats


def _period_key(session: Session) -> tuple[str, int]:
    return session.exam_period, session.exam_year


def compute_progress(
    sessions: list[Session],
    courses: list[Course] | None = None,
) -> dict[str, float]:
    progress: dict[str, float] = {item.key: 0.0 for item in reward_definitions()}
    courses = courses or []
    passed_count = float(sum(1 for course in courses if is_course_passed(course.status)))
    for count, _ in COURSE_PASS_MILESTONES:
        progress[f"courses_passed_{count}"] = passed_count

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
    longest_session = 0.0
    early_count = 0
    late_count = 0

    for session in sessions:
        key = _period_key(session)
        period_hours[key] += session.duration_hours
        period_days[key].add(session.study_date)
        hours_by_date[session.study_date] += session.duration_hours
        if session.difficulty >= 3:
            hard_hours_by_date[session.study_date] += session.duration_hours
        courses_by_date[session.study_date].add(session.course_id)
        hours_by_course[session.course_id] += session.duration_hours
        longest_session = max(longest_session, session.duration_hours)
        if session.start_time < EARLY_START:
            early_count += 1
        if session.start_time >= LATE_START:
            late_count += 1

    best_period_hours = max(period_hours.values()) if period_hours else 0.0
    for hours, _ in PERIOD_HOUR_MILESTONES:
        progress[f"hours_period_{hours}"] = best_period_hours

    dates = [s.study_date for s in sessions]
    streak = float(_best_streak(dates))
    for days in STREAKS:
        progress[f"streak_{days}"] = streak

    best_period_days = float(max((len(days) for days in period_days.values()), default=0))
    for days, _ in PERIOD_DAY_MILESTONES:
        progress[f"period_days_{days}"] = best_period_days

    return_gap = float(_longest_return_gap(dates))
    for days, _ in RETURN_GAPS:
        progress[f"return_gap_{days}"] = return_gap

    best_course_hours = max(hours_by_course.values(), default=0.0)
    studied_count = float(sum(1 for hours in hours_by_course.values() if hours > 0))
    progress["deep_session"] = max(hard_hours_by_date.values(), default=0.0)
    progress["marathon"] = max(hours_by_date.values(), default=0.0)
    progress["long_day"] = max(hours_by_date.values(), default=0.0)
    progress["long_session_3"] = longest_session
    progress["long_session_4"] = longest_session
    progress["course_mastery"] = best_course_hours
    progress["multi_course_day"] = float(
        max((len(courses_on_day) for courses_on_day in courses_by_date.values()), default=0)
    )
    progress["triple_course_day"] = progress["multi_course_day"]
    progress["early_study"] = float(early_count)
    progress["early_study_5"] = float(early_count)
    progress["late_study"] = float(late_count)
    progress["late_study_5"] = float(late_count)
    for hours, _ in COURSE_HOUR_MILESTONES:
        progress[f"course_hours_{hours}"] = best_course_hours
    for count, _ in COURSES_STUDIED_MILESTONES:
        progress[f"courses_studied_{count}"] = studied_count
    return progress


def evaluate_rewards(db: Database, *, persist: bool = True) -> tuple[list[RewardState], list[RewardState]]:
    """Update progress and return (all distinctions, newly unlocked)."""
    sessions = db.list_sessions()
    courses = db.list_courses()
    progress_map = compute_progress(sessions, courses)
    repeat_map = compute_repeats(sessions, courses)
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
        times, last_achieved = repeat_map.get(definition.key, (0, None))
        if not definition.repeatable:
            times = 1 if (unlocked_now or already) else 0
            last_achieved = None
        state = RewardState(
            reward_key=definition.key,
            unlocked_at=unlocked_at if (unlocked_now or already) else None,
            progress=current,
            title=definition.title,
            description=definition.description,
            category=definition.category,
            target=definition.target,
            unlocked=bool(unlocked_at),
            unit=definition.unit,
            repeatable=definition.repeatable,
            times=int(times),
            last_achieved_at=last_achieved,
        )
        all_states.append(state)
        if unlocked_now and not already:
            newly.append(state)
    return all_states, newly


def _unit_for(state: RewardState) -> str:
    if state.unit:
        return state.unit
    if state.reward_key.startswith("hours_") or state.reward_key in {
        "deep_session",
        "marathon",
        "long_day",
        "long_session_3",
        "long_session_4",
        "course_mastery",
        "course_hours_10",
        "course_hours_20",
        "course_hours_40",
        "course_hours_50",
        "course_hours_75",
        "course_hours_100",
    }:
        return "hours"
    if (
        state.reward_key.startswith("streak_")
        or state.reward_key.startswith("period_days_")
        or state.reward_key.startswith("return_gap_")
    ):
        return "days"
    if state.reward_key.startswith("early_study") or state.reward_key.startswith("late_study"):
        return "sessions"
    return "courses"


def format_progress_label(state: RewardState) -> str:
    unit = _unit_for(state)
    if unit == "hours":
        base = f"{format_decimal(state.progress)} / {state.target:.0f} h"
    elif unit == "days":
        base = f"{int(state.progress)} / {int(state.target)} days"
    elif unit == "sessions":
        base = f"{int(state.progress)} / {int(state.target)} sessions"
    else:
        base = f"{int(state.progress)} / {int(state.target)} courses"
    if state.unlocked:
        return base
    return f"{base} · {format_remaining_label(state)}"


def format_remaining_label(state: RewardState) -> str:
    remaining = max(0.0, state.target - state.progress)
    unit = _unit_for(state)
    if unit == "hours":
        return f"{format_decimal(remaining)} h to go"
    count = int(round(remaining))
    if unit == "days":
        noun = "day" if count == 1 else "days"
        return f"{count} {noun} to go"
    if unit == "sessions":
        noun = "session" if count == 1 else "sessions"
        return f"{count} {noun} to go"
    noun = "course" if count == 1 else "courses"
    return f"{count} {noun} to go"


def format_unlock_date(unlocked_at: str | None) -> str:
    if not unlocked_at:
        return ""
    return format_short_date(unlocked_at)


def format_repeat_badge(state: RewardState) -> str:
    if not state.repeatable or state.times < 2:
        return ""
    return f"×{state.times}"


def format_completion_line(state: RewardState) -> str:
    stamp = format_unlock_date(state.unlocked_at)
    last = format_unlock_date(state.last_achieved_at) if state.last_achieved_at else ""
    if stamp and last and last != stamp and state.repeatable and state.times >= 2:
        return f"Completed · {stamp} · Last achieved · {last}"
    if stamp:
        return f"Completed · {stamp}"
    if last and state.repeatable:
        return f"Last achieved · {last}"
    return "Completed"


def progress_ratio(state: RewardState) -> float:
    if state.target <= 0:
        return 0.0
    return max(0.0, min(1.0, state.progress / state.target))


def next_unearned_rewards(states: list[RewardState], limit: int = 3) -> list[RewardState]:
    locked = [state for state in states if not state.unlocked]
    locked.sort(
        key=lambda state: (
            -progress_ratio(state),
            max(0.0, state.target - state.progress),
            state.title,
        )
    )
    return locked[:limit]
