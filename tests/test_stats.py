"""Ημερήσια σύνολα, μνήμη επανεξέτασης και ποσοστιαίες μεταβολές."""

from __future__ import annotations

from datetime import date

from studytracker.database import Database
from studytracker.stats import daily_totals_for_date, overview_stats, percent_change


def test_percent_change_math() -> None:
    assert percent_change(10, 5) == 100.0
    assert percent_change(5, 10) == -50.0
    assert percent_change(0, 0) == 0.0
    assert percent_change(4, 0) is None
    assert percent_change(8, 8) == 0.0


def test_multi_course_daily_totals(populated: Database) -> None:
    sessions = populated.list_sessions()
    totals = daily_totals_for_date(sessions, "2026-10-06")
    # 2.5 + 2.0 ώρες
    assert totals["hours"] == 4.5
    # 2.5*1.45 + 2.0*1.2 = 3.625 + 2.4 = 6.025
    assert totals["effort"] == 6.025
    assert totals["shade"] == 3


def test_retake_memory_across_exam_periods(populated: Database) -> None:
    organic = populated.get_course_by_name("Οργανική Χημεία")
    assert organic is not None
    history = populated.course_period_history(organic.id)
    periods = {(row["exam_period"], row["exam_year"]): row["hours"] for row in history}
    assert periods[("Εαρινή", 2026)] == 3.0
    assert periods[("Χειμερινή", 2026)] == 3.0
    assert populated.course_hours(organic.id) == 6.0
    assert populated.course_hours(organic.id, exam_period="Εαρινή", exam_year=2026) == 3.0


def test_overview_week_and_month_change(db: Database) -> None:
    course = db.add_course("Θερμοδυναμική", "#8F3D4C")
    # Σταθερή Τετάρτη 2026-12-23. Τρέχουσα εβδομάδα Δε 21 – Κυ 27.
    db.add_session(course.id, "Χειμερινή", 2026, "2026-12-22", "09:00", "11:00", 2)
    db.add_session(course.id, "Χειμερινή", 2026, "2026-12-16", "09:00", "10:00", 2)
    db.add_session(course.id, "Χειμερινή", 2026, "2026-12-10", "09:00", "12:00", 2)
    db.add_session(course.id, "Χειμερινή", 2026, "2026-11-10", "09:00", "11:00", 2)

    stats = overview_stats(
        db, exam_period="Χειμερινή", exam_year=2026, today=date(2026, 12, 23)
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
