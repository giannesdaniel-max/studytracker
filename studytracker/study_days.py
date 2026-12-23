"""Numbering of active study days by examination period."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from studytracker.constants import is_all_periods, normalize_exam_period


def unique_sorted_dates(dates: Iterable[str]) -> list[str]:
    return sorted({d for d in dates if d})


def study_day_map(dates: Iterable[str]) -> dict[str, int]:
    """Map each active date to its sequential study-day number (1, 2, 3, ...)."""
    return {day: index for index, day in enumerate(unique_sorted_dates(dates), start=1)}


def study_day_number(dates: Iterable[str], study_date: str) -> int | None:
    mapping = study_day_map(dates)
    return mapping.get(study_date)


def _session_value(session: Mapping[str, Any] | Any, key: str) -> Any:
    if isinstance(session, Mapping):
        return session[key]
    return getattr(session, key)


def study_days_from_sessions(
    sessions: Iterable[Mapping[str, Any] | Any],
    exam_period: str | None = None,
    exam_year: int | None = None,
) -> dict[str, int]:
    dates: list[str] = []
    for session in sessions:
        period = _session_value(session, "exam_period")
        year = int(_session_value(session, "exam_year"))
        wanted = normalize_exam_period(exam_period) if exam_period else None
        stored = normalize_exam_period(period) or period
        if wanted and not is_all_periods(wanted) and stored != wanted:
            continue
        if exam_year is not None and year != int(exam_year):
            continue
        dates.append(_session_value(session, "study_date"))
    return study_day_map(dates)
