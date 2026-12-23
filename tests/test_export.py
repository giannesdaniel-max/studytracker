"""Export, import, and CSV safety."""

from __future__ import annotations

from pathlib import Path

from studytracker.database import Database
from studytracker.export import export_csv, export_json, import_json, sanitize_csv_cell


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
