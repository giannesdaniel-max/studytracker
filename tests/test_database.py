"""Course and session CRUD, overlap detection, and legacy migration."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from studytracker.database import Database, DatabaseError


def test_empty_database_starts_clean(db: Database) -> None:
    assert db.list_courses() == []
    assert db.list_sessions() == []


def test_course_crud(db: Database) -> None:
    course = db.add_course("Thermodynamics", "#8F3D4C", "Active")
    assert course.id > 0
    assert db.get_course(course.id).name == "Thermodynamics"
    updated = db.update_course(course.id, status="Passed", name="Thermodynamics I")
    assert updated.status == "Passed"
    assert updated.name == "Thermodynamics I"
    db.delete_course(course.id)
    assert db.get_course(course.id) is None


def test_duplicate_course_name_rejected(db: Database) -> None:
    db.add_course("Organic Chemistry", "#3B628F")
    with pytest.raises(DatabaseError):
        db.add_course("organic chemistry", "#B0883E")


def test_session_crud_and_duration(db: Database) -> None:
    course = db.add_course("Reaction Kinetics", "#B0883E")
    session = db.add_session(
        course.id, "Winter", 2026, "2026-11-03", "09:00", "11:30", 3, "PFR"
    )
    assert session.duration_hours == 2.5
    edited = db.update_session(session.id, end_time="12:00", notes="PFR and CSTR")
    assert edited.duration_hours == 3.0
    assert edited.notes == "PFR and CSTR"
    db.delete_session(session.id)
    assert db.get_session(session.id) is None


def test_session_requires_existing_course(db: Database) -> None:
    with pytest.raises(DatabaseError):
        db.add_session(99, "Winter", 2026, "2026-11-03", "09:00", "10:00", 1)


def test_delete_course_cascades_sessions(db: Database) -> None:
    course = db.add_course("Physical Separations", "#724D82")
    db.add_session(course.id, "Spring", 2026, "2026-05-10", "09:00", "10:00", 1)
    db.delete_course(course.id)
    assert db.list_sessions() == []


def test_same_day_overlap_detection(db: Database) -> None:
    course = db.add_course("Thermodynamics", "#8F3D4C")
    first = db.add_session(course.id, "Winter", 2026, "2026-12-21", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2026, "2026-12-21", "14:00", "16:00", 2)

    overlaps = db.find_overlapping_sessions("2026-12-21", "10:00", "12:00")
    assert [item.id for item in overlaps] == [first.id]

    adjacent = db.find_overlapping_sessions("2026-12-21", "11:00", "12:00")
    assert adjacent == []

    excluding_self = db.find_overlapping_sessions(
        "2026-12-21", "09:00", "11:00", exclude_id=first.id
    )
    assert excluding_self == []


def test_wal_journal_mode(db: Database) -> None:
    mode = db.connection.execute("PRAGMA journal_mode").fetchone()[0]
    assert str(mode).lower() == "wal"


def test_legacy_greek_database_migrates(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            color_hex TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('Ενεργό', 'Περασμένο', 'Επανεξέταση')),
            created_at TEXT NOT NULL
        );
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            exam_period TEXT NOT NULL CHECK (exam_period IN ('Χειμερινή', 'Εαρινή', 'Σεπτεμβρίου')),
            exam_year INTEGER NOT NULL,
            study_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            duration_hours REAL NOT NULL,
            difficulty INTEGER NOT NULL CHECK (difficulty BETWEEN 1 AND 4),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE rewards (
            reward_key TEXT PRIMARY KEY,
            unlocked_at TEXT,
            progress REAL NOT NULL DEFAULT 0
        );
        INSERT INTO courses (name, color_hex, status, created_at)
        VALUES ('Οργανική Χημεία', '#3B628F', 'Επανεξέταση', '2026-01-01 00:00:00');
        INSERT INTO sessions (
            course_id, exam_period, exam_year, study_date, start_time, end_time,
            duration_hours, difficulty, notes, created_at
        ) VALUES (1, 'Χειμερινή', 2026, '2026-10-06', '09:00', '11:00', 2.0, 3, 'SN1', '2026-10-06 09:00:00');
        """
    )
    conn.commit()
    conn.close()

    db = Database(path)
    course = db.list_courses()[0]
    session = db.list_sessions()[0]
    assert course.status == "Retake"
    assert session.exam_period == "Winter"
    db.close()
