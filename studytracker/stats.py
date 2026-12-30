"""Screen Time-style statistics, daily totals, and heatmap data."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from studytracker.database import Database
from studytracker.effort import daily_effort, session_effort, shade_level
from studytracker.models import DayCourseShare, DaySummary, Session
from studytracker.sittings import period_for_date
from studytracker.study_days import study_days_from_sessions
from studytracker.timeutil import parse_iso_date


def percent_change(current: float, previous: float) -> float | None:
    """Percentage change. Returns None when the previous value is zero and the current is not."""
    current_v = float(current)
    previous_v = float(previous)
    if previous_v == 0:
        if current_v == 0:
            return 0.0
        return None
    return ((current_v - previous_v) / previous_v) * 100.0


def week_bounds(anchor: date) -> tuple[date, date]:
    start = anchor - timedelta(days=anchor.weekday())
    end = start + timedelta(days=6)
    return start, end


def month_bounds(anchor: date) -> tuple[date, date]:
    start = anchor.replace(day=1)
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1, day=1)
    else:
        next_month = start.replace(month=start.month + 1, day=1)
    end = next_month - timedelta(days=1)
    return start, end


def previous_month_bounds(anchor: date) -> tuple[date, date]:
    first = anchor.replace(day=1)
    last_prev = first - timedelta(days=1)
    return month_bounds(last_prev)


def hours_in_range(sessions: list[Session], start: date, end: date) -> float:
    total = 0.0
    for session in sessions:
        day = parse_iso_date(session.study_date)
        if start <= day <= end:
            total += session.duration_hours
    return round(total, 2)


def filter_sessions(
    db: Database,
    exam_period: str | None = None,
    exam_year: int | None = None,
    course_id: int | None = None,
) -> list[Session]:
    return db.list_sessions(
        course_id=course_id,
        exam_period=exam_period,
        exam_year=exam_year,
    )


def comparison_windows(
    today: date,
    *,
    exam_year: int | None = None,
) -> dict[str, date]:
    """Screen Time comparison windows.

    In the current year, compare week/month to date against the same span
    of the previous period. A past year keeps full periods.
    """
    week_start, week_end_full = week_bounds(today)
    month_start, month_end_full = month_bounds(today)
    prev_week_start = week_start - timedelta(days=7)
    prev_month_start, prev_month_end_full = previous_month_bounds(today)
    _, current_year = period_for_date(today)
    current_view = exam_year is None or int(exam_year) == current_year

    if current_view:
        week_end = today
        prev_week_end = prev_week_start + timedelta(days=today.weekday())
        month_end = today
        prev_day = min(today.day, prev_month_end_full.day)
        prev_month_end = prev_month_start.replace(day=prev_day)
    else:
        week_end = week_end_full
        prev_week_end = week_start - timedelta(days=1)
        month_end = month_end_full
        prev_month_end = prev_month_end_full

    return {
        "week_start": week_start,
        "week_end": week_end,
        "prev_week_start": prev_week_start,
        "prev_week_end": prev_week_end,
        "month_start": month_start,
        "month_end": month_end,
        "prev_month_start": prev_month_start,
        "prev_month_end": prev_month_end,
        "week_end_full": week_end_full,
    }


def overview_stats(
    db: Database,
    *,
    exam_period: str | None = None,
    exam_year: int | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    today = today or date.today()
    sessions = filter_sessions(db, exam_period=exam_period, exam_year=exam_year)
    total_hours = round(sum(s.duration_hours for s in sessions), 2)
    active_days = len({s.study_date for s in sessions})

    windows = comparison_windows(today, exam_year=exam_year)
    week_start = windows["week_start"]
    hours_week = hours_in_range(sessions, windows["week_start"], windows["week_end"])
    hours_prev_week = hours_in_range(
        sessions, windows["prev_week_start"], windows["prev_week_end"]
    )
    hours_month = hours_in_range(sessions, windows["month_start"], windows["month_end"])
    hours_prev_month = hours_in_range(
        sessions, windows["prev_month_start"], windows["prev_month_end"]
    )

    weekly_bars = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        weekly_bars.append(
            {
                "date": day.isoformat(),
                "weekday": day.weekday(),
                "hours": hours_in_range(sessions, day, day),
            }
        )

    return {
        "total_hours": total_hours,
        "hours_this_week": hours_week,
        "hours_previous_week": hours_prev_week,
        "week_change_pct": percent_change(hours_week, hours_prev_week),
        "hours_this_month": hours_month,
        "hours_previous_month": hours_prev_month,
        "month_change_pct": percent_change(hours_month, hours_prev_month),
        "active_study_days": active_days,
        "weekly_bars": weekly_bars,
        "session_count": len(sessions),
    }


def group_sessions_by_date(sessions: list[Session]) -> dict[str, list[Session]]:
    grouped: dict[str, list[Session]] = defaultdict(list)
    for session in sessions:
        grouped[session.study_date].append(session)
    return dict(grouped)


def day_summaries(
    db: Database,
    *,
    exam_period: str | None = None,
    exam_year: int | None = None,
    course_id: int | None = None,
    calendar_year: int | None = None,
) -> dict[str, DaySummary]:
    sessions = filter_sessions(
        db, exam_period=exam_period, exam_year=exam_year, course_id=course_id
    )
    if calendar_year is not None:
        sessions = [s for s in sessions if s.study_date.startswith(f"{calendar_year:04d}-")]

    day_map = study_days_from_sessions(sessions, exam_period=exam_period, exam_year=exam_year)
    grouped = group_sessions_by_date(sessions)
    summaries: dict[str, DaySummary] = {}
    for study_date, day_sessions in grouped.items():
        hours = round(sum(s.duration_hours for s in day_sessions), 2)
        effort = daily_effort(
            {"duration_hours": s.duration_hours, "difficulty": s.difficulty} for s in day_sessions
        )
        shares: dict[int, DayCourseShare] = {}
        for session in day_sessions:
            share = shares.get(session.course_id)
            sess_effort = session_effort(session.duration_hours, session.difficulty)
            if share is None:
                shares[session.course_id] = DayCourseShare(
                    course_id=session.course_id,
                    course_name=session.course_name,
                    color_hex=session.color_hex,
                    hours=session.duration_hours,
                    effort=sess_effort,
                )
            else:
                share.hours += session.duration_hours
                share.effort += sess_effort
        ordered = sorted(shares.values(), key=lambda item: (-item.hours, item.course_name))
        summaries[study_date] = DaySummary(
            study_date=study_date,
            hours=hours,
            effort=round(effort, 4),
            shade=shade_level(effort),
            courses=ordered,
            sessions=sorted(day_sessions, key=lambda s: (s.start_time, s.id)),
            study_day_number=day_map.get(study_date),
        )
    return summaries


def daily_totals_for_date(sessions: list[Session], study_date: str) -> dict[str, float]:
    day_sessions = [s for s in sessions if s.study_date == study_date]
    hours = round(sum(s.duration_hours for s in day_sessions), 2)
    effort = daily_effort(
        {"duration_hours": s.duration_hours, "difficulty": s.difficulty} for s in day_sessions
    )
    return {"hours": hours, "effort": effort, "shade": float(shade_level(effort))}
