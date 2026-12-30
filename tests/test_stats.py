"""Daily totals, retake memory, and percentage changes."""

from __future__ import annotations

from datetime import date

from studytracker.database import Database
from studytracker.stats import comparison_windows, daily_totals_for_date, overview_stats, percent_change


def test_percent_change_math() -> None:
    assert percent_change(10, 5) == 100.0
    assert percent_change(5, 10) == -50.0
    assert percent_change(0, 0) == 0.0
    assert percent_change(4, 0) is None
    assert percent_change(8, 8) == 0.0


def test_multi_course_daily_totals(populated: Database) -> None:
    sessions = populated.list_sessions()
    totals = daily_totals_for_date(sessions, "2026-10-06")
    # 2.5 + 2.0 hours
    assert totals["hours"] == 4.5
    # 2.5*1.45 + 2.0*1.2 = 3.625 + 2.4 = 6.025
    assert totals["effort"] == 6.025
    assert totals["shade"] == 3


def test_retake_memory_across_exam_periods(populated: Database) -> None:
    organic = populated.get_course_by_name("Organic Chemistry")
    assert organic is not None
    history = populated.course_period_history(organic.id)
    periods = {(row["exam_period"], row["exam_year"]): row["hours"] for row in history}
    assert periods[("Spring", 2026)] == 3.0
    assert periods[("Winter", 2026)] == 3.0
    assert populated.course_hours(organic.id) == 6.0
    assert populated.course_hours(organic.id, exam_period="Spring", exam_year=2026) == 3.0


def test_overview_week_and_month_change(db: Database) -> None:
    course = db.add_course("Thermodynamics", "#8F3D4C")
    # Fixed Wednesday 2026-12-23. Current week Mon 21 – Sun 27.
    db.add_session(course.id, "Winter", 2026, "2026-12-22", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2026, "2026-12-16", "09:00", "10:00", 2)
    db.add_session(course.id, "Winter", 2026, "2026-12-10", "09:00", "12:00", 2)
    db.add_session(course.id, "Winter", 2026, "2026-11-10", "09:00", "11:00", 2)

    stats = overview_stats(
        db, exam_period="Winter", exam_year=2026, today=date(2026, 12, 23)
    )
    assert stats["hours_this_week"] == 2.0
    assert stats["hours_previous_week"] == 1.0
    assert stats["week_change_pct"] == 100.0
    assert stats["hours_this_month"] == 6.0
    assert stats["hours_previous_month"] == 2.0
    assert stats["month_change_pct"] == 200.0
    assert stats["active_study_days"] == 4
    assert stats["total_hours"] == 8.0
    assert len(stats["weekly_bars"]) == 7


def test_partial_week_and_month_comparisons(db: Database) -> None:
    course = db.add_course("Thermodynamics", "#8F3D4C")
    today = date(2026, 12, 23)  # Wednesday
    # Current week-to-date: Tue 22 = 2.0 h
    db.add_session(course.id, "Winter", 2026, "2026-12-22", "09:00", "11:00", 2)
    # Previous week same weekday span Mon 14 – Wed 16: Wed 16 = 1.0 h
    db.add_session(course.id, "Winter", 2026, "2026-12-16", "09:00", "10:00", 2)
    # Previous week after Wednesday must not count in the partial comparison.
    db.add_session(course.id, "Winter", 2026, "2026-12-20", "09:00", "13:00", 2)
    # Month-to-date includes 22, 16, 20, 10.
    db.add_session(course.id, "Winter", 2026, "2026-12-10", "09:00", "12:00", 2)
    # Previous month day 1–23 includes 10 Nov; 28 Nov must be excluded.
    db.add_session(course.id, "Winter", 2026, "2026-11-10", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2026, "2026-11-28", "09:00", "12:00", 2)

    stats = overview_stats(db, exam_period="Winter", exam_year=2026, today=today)
    assert stats["hours_this_week"] == 2.0
    assert stats["hours_previous_week"] == 1.0
    assert stats["week_change_pct"] == 100.0
    assert stats["hours_this_month"] == 10.0
    assert stats["hours_previous_month"] == 2.0
    assert stats["month_change_pct"] == 400.0


def test_past_year_uses_full_period_comparison(db: Database) -> None:
    course = db.add_course("Thermodynamics", "#8F3D4C")
    # View a past year while "today" is 23 Dec 2026. Full week/month windows apply
    # to the calendar of `today`, so sessions in 2025 are filtered out by exam_year.
    db.add_session(course.id, "Winter", 2025, "2025-12-22", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2025, "2025-12-16", "09:00", "10:00", 2)
    db.add_session(course.id, "Winter", 2026, "2026-12-22", "09:00", "14:00", 2)
    db.add_session(course.id, "Winter", 2026, "2026-12-20", "09:00", "12:00", 2)

    current = overview_stats(db, exam_year=2026, today=date(2026, 12, 23))
    past = overview_stats(db, exam_year=2025, today=date(2026, 12, 23))
    assert current["hours_this_week"] == 5.0
    # Past-year view keeps the full previous week, including Sunday 20 Dec 2026,
    # but those 2026 rows are excluded by the exam_year filter.
    assert past["hours_this_week"] == 0.0
    assert past["total_hours"] == 3.0


def test_january_rollover_keeps_winter_academic_year_as_current_view() -> None:
    windows = comparison_windows(date(2027, 1, 15), exam_year=2026)
    assert windows["week_end"] == date(2027, 1, 15)
    past = comparison_windows(date(2027, 1, 15), exam_year=2025)
    assert past["week_end"] != date(2027, 1, 15)
