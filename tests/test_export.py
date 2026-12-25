"""Export, import, and CSV safety."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from studytracker.database import Database, DatabaseError
from studytracker.export import export_csv, export_json, import_json, sanitize_csv_cell
from studytracker.timeutil import TimeValidationError


def test_csv_formula_injection_safety() -> None:
    assert sanitize_csv_cell("=CMD()") == "'=CMD()"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell("safe text") == "safe text"


def test_json_roundtrip(populated: Database, tmp_path: Path) -> None:
    path = tmp_path / "backup.json"
    export_json(populated, path)
    restored = Database(tmp_path / "restored.db")
    import_json(restored, path)
    assert len(restored.list_courses()) == len(populated.list_courses())
    assert len(restored.list_sessions()) == len(populated.list_sessions())
    names = {course.name for course in restored.list_courses()}
    assert "Organic Chemistry" in names
    populated.update_course(populated.get_course_by_name("Thermodynamics").id, semester=4)
    export_json(populated, path)
    restored_semester = Database(tmp_path / "restored-semester.db")
    import_json(restored_semester, path)
    thermo = restored_semester.get_course_by_name("Thermodynamics")
    assert thermo is not None
    assert thermo.semester == 4
    restored.close()
    restored_semester.close()


def test_csv_export_contains_headers_and_rows(populated: Database, tmp_path: Path) -> None:
    path = tmp_path / "sessions.csv"
    export_csv(populated, path)
    text = path.read_text(encoding="utf-8-sig")
    assert "date" in text
    assert "Transport Phenomena II" in text
    course = populated.get_course_by_name("Thermodynamics")
    assert course is not None
    populated.add_session(
        course.id, "Winter", 2026, "2026-12-20", "09:00", "10:00", 1, "=1+1"
    )
    export_csv(populated, path)
    text = path.read_text(encoding="utf-8-sig")
    assert "'=1+1" in text


def test_sqlite_backup(populated: Database, tmp_path: Path) -> None:
    dest = tmp_path / "copy.db"
    populated.backup_to(dest)
    copied = Database(dest)
    assert len(copied.list_sessions()) == len(populated.list_sessions())
    copied.close()


def _archive_snapshot(db: Database) -> tuple[list[tuple], list[tuple], dict]:
    courses = [
        (
            course.id,
            course.name,
            course.color_hex,
            course.status,
            course.semester,
            course.passed_period,
            course.target_period,
            course.failed_period,
        )
        for course in db.list_courses()
    ]
    sessions = [
        (
            session.id,
            session.course_id,
            session.study_date,
            session.start_time,
            session.end_time,
            session.notes,
        )
        for session in db.list_sessions()
    ]
    return courses, sessions, db.list_reward_rows()


def test_malformed_json_import_leaves_existing_data_intact(
    populated: Database, tmp_path: Path
) -> None:
    populated.upsert_reward("hours_total_10", "2026-12-01 10:00:00", 12.0)
    before = _archive_snapshot(populated)
    path = tmp_path / "broken-backup.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "courses": [
                    {
                        "id": 1,
                        "name": "Imported Course",
                        "color_hex": "#3B628F",
                        "status": "Not passed yet",
                    }
                ],
                "sessions": [
                    {
                        "course_id": 1,
                        "exam_period": "Winter",
                        "exam_year": 2026,
                        "study_date": "not-a-date",
                        "start_time": "09:00",
                        "end_time": "10:00",
                        "difficulty": 2,
                        "notes": "broken",
                    }
                ],
                "rewards": [],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises((DatabaseError, TimeValidationError, ValueError)):
        import_json(populated, path)
    assert _archive_snapshot(populated) == before
    assert populated.get_course_by_name("Imported Course") is None
    assert populated.get_course_by_name("Thermodynamics") is not None


def test_replace_all_rolls_back_when_a_later_session_is_invalid(populated: Database) -> None:
    before = _archive_snapshot(populated)
    with pytest.raises((DatabaseError, TimeValidationError, ValueError)):
        populated.replace_all(
            [
                {
                    "id": 11,
                    "name": "Imported Course",
                    "color_hex": "#3B628F",
                    "status": "Not passed yet",
                }
            ],
            [
                {
                    "course_id": 11,
                    "exam_period": "Winter",
                    "exam_year": 2026,
                    "study_date": "2026-11-03",
                    "start_time": "09:00",
                    "end_time": "10:00",
                    "difficulty": 2,
                    "notes": "ok",
                },
                {
                    "course_id": 11,
                    "exam_period": "Winter",
                    "exam_year": 2026,
                    "study_date": "2026-11-04",
                    "start_time": "09:00",
                    "end_time": "08:00",
                    "difficulty": 2,
                    "notes": "end before start",
                },
            ],
        )
    assert _archive_snapshot(populated) == before
