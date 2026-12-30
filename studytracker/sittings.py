"""Examination sittings, date inference, and the retake rule."""

from __future__ import annotations

import calendar
from datetime import date

from studytracker.constants import EXAM_PERIODS, normalize_exam_period
from studytracker.timeutil import parse_iso_date

PERIOD_ORDER = {period: index for index, period in enumerate(EXAM_PERIODS, start=1)}
SITTING_END_MONTH = {"Winter": 2, "Spring": 6, "September": 9}


def format_sitting(period: str | None, year: int | None) -> str:
    if not period or year is None:
        return ""
    return f"{period} {int(year)}"


def sitting_sort_key(period: str, year: int) -> tuple[int, int]:
    """Order sittings by the calendar year in which their examinations fall."""
    exam_year = int(year) + 1 if period == "Winter" else int(year)
    return (exam_year, PERIOD_ORDER.get(period, 99))


def period_for_date(value: date | str) -> tuple[str, int]:
    """Return the examination sitting that a study date belongs to.

    An exam period is identified by the academic year in which its studying
    starts:

    - Winter 2026: October 2026 through the January/February 2027 examinations
    - Spring 2026: March through the June 2026 examinations
    - September 2026: July through the September 2026 examinations

    January and February therefore belong to the previous Winter sitting.
    """
    day = parse_iso_date(value) if isinstance(value, str) else value
    if day.month <= 2:
        return "Winter", day.year - 1
    if day.month <= 6:
        return "Spring", day.year
    if day.month <= 9:
        return "September", day.year
    return "Winter", day.year


def sitting_for_date(value: date | str) -> tuple[str, int]:
    """Alias kept for existing call sites; uses the academic-year convention."""
    return period_for_date(value)


def default_target_period_year(today: date | None = None) -> tuple[str, int]:
    return period_for_date(today or date.today())


def sitting_end_date(period: str, year: int) -> date:
    """Last calendar day of the examination month for this sitting."""
    month = SITTING_END_MONTH.get(period, 12)
    end_year = int(year) + 1 if period == "Winter" else int(year)
    last_day = calendar.monthrange(end_year, month)[1]
    return date(end_year, month, last_day)


def is_sitting_overdue(period: str, year: int, today: date | None = None) -> bool:
    """A sitting is overdue after its examination month has ended."""
    today = today or date.today()
    return today > sitting_end_date(period, int(year))


def usual_period_for_semester(semester: int | None) -> str | None:
    """Odd semesters usually sit in Winter; even semesters usually sit in Spring."""
    if semester is None:
        return None
    return "Winter" if int(semester) % 2 else "Spring"


def next_sitting_for_period(period: str, today: date | None = None) -> tuple[str, int]:
    """Return the next sitting of ``period`` that has not yet ended."""
    today = today or date.today()
    if period not in EXAM_PERIODS:
        return period_for_date(today)
    _, academic_year = period_for_date(today)
    year = academic_year
    if period == "Winter":
        # After February the current Winter sitting has ended; the next Winter
        # year is the academic year that starts that autumn.
        if is_sitting_overdue(period, year, today):
            year += 1
        return period, year
    if is_sitting_overdue(period, today.year, today):
        return period, today.year + 1
    return period, today.year


def suggested_target_from_semester(
    semester: int | None,
    today: date | None = None,
) -> tuple[str, int] | None:
    period = usual_period_for_semester(semester)
    if period is None:
        return None
    return next_sitting_for_period(period, today)


def retake_targets(failed_period: str | None, failed_year: int | None) -> list[tuple[str, int]]:
    """Sittings allowed after an unsuccessful examination.

    A retake is sat either in the next September sitting, or one year later in
    the same examination period. A September fail can only be retaken the
    following September. Winter examinations fall in January/February of the
    following calendar year, so the September retake uses that later year.
    """
    period = normalize_exam_period(failed_period) if failed_period else None
    if period not in EXAM_PERIODS or failed_year is None:
        return []
    year = int(failed_year)
    if period == "Winter":
        return [("September", year + 1), ("Winter", year + 1)]
    if period == "Spring":
        return [("September", year), ("Spring", year + 1)]
    return [("September", year + 1)]


def suggested_retake_target(
    failed_period: str | None,
    failed_year: int | None,
    today: date | None = None,
) -> tuple[str, int] | None:
    """Prefer the soonest allowed retake sitting that has not yet ended."""
    options = retake_targets(failed_period, failed_year)
    if not options:
        return None
    today = today or date.today()
    upcoming = [item for item in options if not is_sitting_overdue(item[0], item[1], today)]
    chosen = upcoming[0] if upcoming else options[-1]
    return chosen


def is_allowed_retake_target(
    failed_period: str | None,
    failed_year: int | None,
    target_period: str | None,
    target_year: int | None,
) -> bool:
    if not target_period or target_year is None:
        return True
    allowed = retake_targets(failed_period, failed_year)
    if not allowed:
        return True
    return (target_period, int(target_year)) in allowed


def sitting_is_after(
    later_period: str,
    later_year: int,
    earlier_period: str,
    earlier_year: int,
) -> bool:
    return sitting_sort_key(later_period, later_year) > sitting_sort_key(earlier_period, earlier_year)


def heatmap_span_for_view(period: str | None, year: int) -> tuple[date, date]:
    """Calendar span shown on the overview heatmap for a period/year filter."""
    year = int(year)
    if period == "Winter":
        last_feb = calendar.monthrange(year + 1, 2)[1]
        return date(year, 9, 1), date(year + 1, 2, last_feb)
    if period == "Spring":
        return date(year, 3, 1), date(year, 6, 30)
    if period == "September":
        return date(year, 7, 1), date(year, 9, 30)
    last_feb = calendar.monthrange(year + 1, 2)[1]
    return date(year, 1, 1), date(year + 1, 2, last_feb)
