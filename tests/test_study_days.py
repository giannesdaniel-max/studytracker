"""Αρίθμηση ημερών διαβάσματος και αναδρομική ανακατάταξη."""

from __future__ import annotations

from studytracker.database import Database
from studytracker.stats import day_summaries
from studytracker.study_days import study_day_map, study_days_from_sessions


def test_study_day_map_chronological() -> None:
    mapping = study_day_map(["2026-10-08", "2026-10-06", "2026-10-06", "2026-10-07"])
    assert mapping == {"2026-10-06": 1, "2026-10-07": 2, "2026-10-08": 3}


def test_backfill_recalculates_numbers(populated: Database) -> None:
    course = populated.get_course_by_name("Φαινόμενα Μεταφοράς 2")
    assert course is not None
    before = day_summaries(populated, exam_period="Χειμερινή", exam_year=2026)
    assert before["2026-10-06"].study_day_number == 1
    assert before["2026-10-07"].study_day_number == 2
    assert before["2026-10-08"].study_day_number == 3

    populated.add_session(
        course.id, "Χειμερινή", 2026, "2026-10-05", "18:00", "20:00", 3, "αναδρομή"
    )
    after = day_summaries(populated, exam_period="Χειμερινή", exam_year=2026)
    assert after["2026-10-05"].study_day_number == 1
    assert after["2026-10-06"].study_day_number == 2
    assert after["2026-10-07"].study_day_number == 3
    assert after["2026-10-08"].study_day_number == 4


def test_study_days_are_scoped_to_exam_period(populated: Database) -> None:
    sessions = [s.to_dict() for s in populated.list_sessions()]
    winter = study_days_from_sessions(sessions, exam_period="Χειμερινή", exam_year=2026)
    spring = study_days_from_sessions(sessions, exam_period="Εαρινή", exam_year=2026)
    assert winter["2026-10-06"] == 1
    assert spring["2026-05-12"] == 1
    assert "2026-05-12" not in winter
