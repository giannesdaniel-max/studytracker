"""Half-hour time validation, duration, and English display formatting."""

from __future__ import annotations

import re
from datetime import date, datetime, time

from studytracker.constants import HALF_HOUR_TIMES

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):(00|30)$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TimeValidationError(ValueError):
    """Invalid session time or duration."""


def is_half_hour(value: str) -> bool:
    return bool(_TIME_RE.fullmatch(value or ""))


def parse_hhmm(value: str) -> time:
    if not is_half_hour(value):
        raise TimeValidationError(
            "Time must use HH:MM and fall strictly on :00 or :30."
        )
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def minutes_from_midnight(value: str) -> int:
    parsed = parse_hhmm(value)
    return parsed.hour * 60 + parsed.minute


def duration_hours(start_time: str, end_time: str) -> float:
    start_m = minutes_from_midnight(start_time)
    end_m = minutes_from_midnight(end_time)
    delta = end_m - start_m
    if delta <= 0:
        raise TimeValidationError("The end time must be later than the start time.")
    if delta % 30 != 0:
        raise TimeValidationError("Duration must use 0.5 hour steps.")
    return delta / 60.0


def parse_iso_date(value: str) -> date:
    if not _DATE_RE.fullmatch(value or ""):
        raise TimeValidationError("The date must use YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise TimeValidationError("Invalid date.") from exc


def parse_display_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = (value or "").strip()
    if "T" in text:
        text = text.split("T", 1)[0]
    elif " " in text:
        text = text.split(" ", 1)[0]
    return parse_iso_date(text)


def format_long_date(value: date | str) -> str:
    from studytracker.constants import MONTH_LABELS_FULL, WEEKDAY_LABELS_FULL

    parsed = parse_display_date(value)
    weekday = WEEKDAY_LABELS_FULL[parsed.weekday()]
    month = MONTH_LABELS_FULL[parsed.month - 1]
    return f"{weekday}, {parsed.day} {month} {parsed.year}"


def format_greek_date(value: date | str) -> str:
    """Compatibility alias for the long academic date."""
    return format_long_date(value)


def format_table_date(value: date | str) -> str:
    parsed = parse_display_date(value)
    return f"{parsed.day:02d}/{parsed.month:02d}/{parsed.year:04d}"


def format_short_date(value: date | datetime | str) -> str:
    from studytracker.constants import MONTH_LABELS_SHORT

    parsed = parse_display_date(value)
    return f"{parsed.day} {MONTH_LABELS_SHORT[parsed.month - 1]} {parsed.year}"


def format_short_greek_date(value: date | datetime | str) -> str:
    return format_short_date(value)


def format_decimal(value: float, digits: int = 1) -> str:
    return f"{float(value):.{digits}f}"


def today_iso() -> str:
    return date.today().isoformat()


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def half_hour_choices() -> tuple[str, ...]:
    return HALF_HOUR_TIMES
