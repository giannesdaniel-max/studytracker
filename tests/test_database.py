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
    updated = db.update_course(
        course.id,
        status="Passed",
        name="Thermodynamics I",
        passed_period="Winter",
        passed_year=2026,
    )
    assert updated.status == "Passed"
    assert updated.name == "Thermodynamics I"
    assert updated.passed_period == "Winter"
    assert updated.passed_year == 2026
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


def test_english_legacy_status_migrates_without_losing_rows(tmp_path: Path) -> None:
    path = tmp_path / "english-legacy.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            color_hex TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('Active', 'Passed', 'Retake')),
            created_at TEXT NOT NULL
        );
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            exam_period TEXT NOT NULL CHECK (exam_period IN ('Winter', 'Spring', 'September')),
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
        INSERT INTO courses (id, name, color_hex, status, created_at) VALUES
            (1, 'Thermodynamics', '#8F3D4C', 'Active', '2026-01-01 00:00:00'),
            (2, 'Physical Separations', '#724D82', 'Passed', '2026-01-01 00:00:00'),
            (3, 'Organic Chemistry', '#3B628F', 'Retake', '2026-01-01 00:00:00');
        INSERT INTO sessions (
            course_id, exam_period, exam_year, study_date, start_time, end_time,
            duration_hours, difficulty, notes, created_at
        ) VALUES
            (1, 'Winter', 2026, '2026-10-06', '09:00', '11:00', 2.0, 3, 'Rankine', '2026-10-06 09:00:00'),
            (2, 'Spring', 2026, '2026-05-10', '09:00', '10:30', 1.5, 1, 'McCabe', '2026-05-10 09:00:00');
        INSERT INTO rewards (reward_key, unlocked_at, progress)
        VALUES ('hours_total_10', '2026-12-01 10:00:00', 12.0);
        """
    )
    conn.commit()
    conn.close()

    db = Database(path)
    courses = {course.name: course for course in db.list_courses()}
    assert set(courses) == {"Thermodynamics", "Physical Separations", "Organic Chemistry"}
    assert courses["Thermodynamics"].status == "Not passed yet"
    assert courses["Organic Chemistry"].status == "Retake"
    assert courses["Physical Separations"].status == "Passed"
    assert len(db.list_sessions()) == 2
    rewards = db.list_reward_rows()
    assert rewards["hours_total_10"]["unlocked_at"] == "2026-12-01 10:00:00"
    db.close()


def test_course_pass_and_target_fields(db: Database) -> None:
    passed = db.add_course(
        "Physical Separations",
        "#724D82",
        "Passed",
        passed_period="September",
        passed_year=2026,
        passed_date="2026-09-12",
    )
    pending = db.add_course(
        "Thermodynamics",
        "#8F3D4C",
        "Not passed yet",
        target_period="Winter",
        target_year=2027,
    )
    assert passed.standing_label() == "Passed · September 2026 · 12 Sep 2026"
    assert pending.standing_label() == "Target · Winter 2027"
    updated = db.update_course(
        pending.id,
        status="Passed",
        passed_period="Winter",
        passed_year=2027,
        passed_date=None,
    )
    assert updated.status == "Passed"
    assert updated.target_period is None
    assert updated.passed_period == "Winter"


def test_retake_status_keeps_failed_and_target_sittings(db: Database) -> None:
    course = db.add_course(
        "Organic Chemistry",
        "#3B628F",
        "Retake",
        failed_period="Spring",
        failed_year=2026,
        target_period="Winter",
        target_year=2027,
    )
    db.add_session(course.id, "Spring", 2026, "2026-05-12", "09:00", "12:00", 3, "NMR")
    db.add_session(course.id, "Winter", 2026, "2026-10-08", "10:00", "13:00", 4, "SN1")
    assert course.status == "Retake"
    assert course.failed_period == "Spring"
    assert course.failed_year == 2026
    assert course.target_period == "Winter"
    assert course.target_year == 2027
    history = {(row["exam_period"], row["exam_year"]) for row in db.course_period_history(course.id)}
    assert history == {("Spring", 2026), ("Winter", 2026)}
    assert (
        course.standing_label()
        == "Retake · Spring 2026 · Target Winter 2027"
    )


def test_pr5_pass_status_database_keeps_passed_and_not_passed(tmp_path: Path) -> None:
    path = tmp_path / "pr5.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            color_hex TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('Not passed yet', 'Passed')),
            passed_period TEXT,
            passed_year INTEGER,
            passed_date TEXT,
            target_period TEXT,
            target_year INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            exam_period TEXT NOT NULL CHECK (exam_period IN ('Winter', 'Spring', 'September')),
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
        INSERT INTO courses (
            id, name, color_hex, status, passed_period, passed_year, passed_date,
            target_period, target_year, created_at
        ) VALUES
            (1, 'Thermodynamics', '#8F3D4C', 'Not passed yet', NULL, NULL, NULL, 'Winter', 2027, '2026-01-01 00:00:00'),
            (2, 'Physical Separations', '#724D82', 'Passed', 'September', 2026, '2026-09-12', NULL, NULL, '2026-01-01 00:00:00');
        INSERT INTO sessions (
            course_id, exam_period, exam_year, study_date, start_time, end_time,
            duration_hours, difficulty, notes, created_at
        ) VALUES (1, 'Winter', 2026, '2026-10-06', '09:00', '11:00', 2.0, 3, 'Rankine', '2026-10-06 09:00:00');
        INSERT INTO rewards (reward_key, unlocked_at, progress)
        VALUES ('hours_total_10', '2026-12-01 10:00:00', 12.0);
        """
    )
    conn.commit()
    conn.close()

    db = Database(path)
    courses = {course.name: course for course in db.list_courses()}
    assert courses["Thermodynamics"].status == "Not passed yet"
    assert courses["Thermodynamics"].target_period == "Winter"
    assert courses["Thermodynamics"].target_year == 2027
    assert courses["Physical Separations"].status == "Passed"
    assert courses["Physical Separations"].passed_period == "September"
    assert courses["Physical Separations"].passed_year == 2026
    assert len(db.list_sessions()) == 1
    assert db.list_reward_rows()["hours_total_10"]["unlocked_at"] == "2026-12-01 10:00:00"
    db.close()


def test_semester_roundtrip_and_validation(db: Database) -> None:
    course = db.add_course("Thermodynamics", "#8F3D4C", semester=4)
    assert course.semester == 4
    updated = db.update_course(course.id, semester=5)
    assert updated.semester == 5
    cleared = db.update_course(course.id, semester=None)
    assert cleared.semester is None
    with pytest.raises(DatabaseError):
        db.add_course("Bad Semester", "#3B628F", semester=11)
    with pytest.raises(DatabaseError):
        db.update_course(course.id, semester=0)


def test_semester_column_migrates_without_losing_rows(tmp_path: Path) -> None:
    path = tmp_path / "pre-semester.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            color_hex TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('Not passed yet', 'Passed', 'Retake')),
            passed_period TEXT,
            passed_year INTEGER,
            passed_date TEXT,
            target_period TEXT,
            target_year INTEGER,
            failed_period TEXT,
            failed_year INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            exam_period TEXT NOT NULL CHECK (exam_period IN ('Winter', 'Spring', 'September')),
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
        INSERT INTO courses (
            id, name, color_hex, status, passed_period, passed_year, passed_date,
            target_period, target_year, failed_period, failed_year, created_at
        ) VALUES
            (1, 'Thermodynamics', '#8F3D4C', 'Not passed yet', NULL, NULL, NULL, 'Winter', 2027, NULL, NULL, '2026-01-01 00:00:00'),
            (2, 'Physical Separations', '#724D82', 'Passed', 'September', 2026, '2026-09-12', NULL, NULL, NULL, NULL, '2026-01-01 00:00:00');
        INSERT INTO sessions (
            course_id, exam_period, exam_year, study_date, start_time, end_time,
            duration_hours, difficulty, notes, created_at
        ) VALUES (1, 'Winter', 2026, '2026-10-06', '09:00', '11:00', 2.0, 3, 'Rankine', '2026-10-06 09:00:00');
        """
    )
    conn.commit()
    conn.close()

    db = Database(path)
    courses = {course.name: course for course in db.list_courses()}
    assert courses["Thermodynamics"].semester is None
    assert courses["Thermodynamics"].target_period == "Winter"
    assert courses["Physical Separations"].status == "Passed"
    assert courses["Physical Separations"].passed_period == "September"
    assert len(db.list_sessions()) == 1
    saved = db.update_course(courses["Thermodynamics"].id, semester=4)
    assert saved.semester == 4
    db.close()

    reopened = Database(path)
    assert reopened.get_course_by_name("Thermodynamics").semester == 4
    reopened.close()


def test_winter_exam_year_migration_is_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "winter-year.db"
    db = Database(path)
    course = db.add_course("Thermodynamics", "#8F3D4C")
    db.add_session(course.id, "Winter", 2026, "2026-10-06", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2027, "2026-12-30", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2027, "2027-01-15", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2027, "2027-02-10", "09:00", "11:00", 2)
    db.add_session(course.id, "Winter", 2027, "2026-09-29", "09:00", "11:00", 2)
    db.add_session(course.id, "Spring", 2026, "2026-05-12", "09:00", "11:00", 2)
    db.close()

    migrated = Database(path)
    years = {
        (session.study_date, session.exam_period): session.exam_year
        for session in migrated.list_sessions()
    }
    assert years[("2026-10-06", "Winter")] == 2026
    assert years[("2026-12-30", "Winter")] == 2026
    assert years[("2027-01-15", "Winter")] == 2026
    assert years[("2027-02-10", "Winter")] == 2026
    assert years[("2026-09-29", "Winter")] == 2026
    assert years[("2026-05-12", "Spring")] == 2026
    migrated.close()

    again = Database(path)
    years_again = {
        (session.study_date, session.exam_period): session.exam_year
        for session in again.list_sessions()
    }
    assert years_again == years
    again.close()

