"""Επικύρωση ωρών σε βήματα μισής ώρας και υπολογισμός διάρκειας."""

from __future__ import annotations

import re
from datetime import date, datetime, time

from studytracker.constants import HALF_HOUR_TIMES

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):(00|30)$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TimeValidationError(ValueError):
    """Μη έγκυρη ώρα ή διάρκεια συνεδρίας."""


def is_half_hour(value: str) -> bool:
    return bool(_TIME_RE.fullmatch(value or ""))


def parse_hhmm(value: str) -> time:
    if not is_half_hour(value):
        raise TimeValidationError(
            "Η ώρα πρέπει να είναι σε μορφή ΩΩ:ΛΛ και αυστηρά σε :00 ή :30."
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
        raise TimeValidationError("Η ώρα λήξης πρέπει να είναι μεταγενέστερη της έναρξης.")
    if delta % 30 != 0:
        raise TimeValidationError("Η διάρκεια πρέπει να είναι σε βήματα 0,5 ωρών.")
    return delta / 60.0


def parse_iso_date(value: str) -> date:
    if not _DATE_RE.fullmatch(value or ""):
        raise TimeValidationError("Η ημερομηνία πρέπει να είναι σε μορφή ΕΕΕΕ-ΜΜ-ΗΗ.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise TimeValidationError("Μη έγκυρη ημερομηνία.") from exc


def format_greek_date(value: date | str) -> str:
    from studytracker.constants import MONTH_LABELS_FULL, WEEKDAY_LABELS_FULL

    if isinstance(value, str):
        value = parse_iso_date(value)
    weekday = WEEKDAY_LABELS_FULL[value.weekday()]
    month = MONTH_LABELS_FULL[value.month - 1]
    return f"{weekday}, {value.day} {month} {value.year}"


def today_iso() -> str:
    return date.today().isoformat()


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def half_hour_choices() -> tuple[str, ...]:
    return HALF_HOUR_TIMES
