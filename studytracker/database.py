"""SQLite layer for courses, sessions, and rewards."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from studytracker.constants import (
    COURSE_STATUS_PASSED,
    COURSE_STATUS_RETAKE,
    COURSE_STATUSES,
    DEFAULT_COURSE_STATUS,
    DIFFICULTY_LABELS,
    EXAM_PERIODS,
    is_all_periods,
    is_course_passed,
    is_course_retake,
    next_palette_color,
    normalize_course_status,
    normalize_exam_period,
    normalize_hex_color,
    normalize_semester,
)
from studytracker.models import Course, Session
from studytracker.paths import default_db_path
from studytracker.sittings import period_for_date
from studytracker.timeutil import duration_hours, minutes_from_midnight, now_iso, parse_iso_date

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    color_hex TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Not passed yet', 'Passed', 'Retake')),
    passed_period TEXT CHECK (passed_period IS NULL OR passed_period IN ('Winter', 'Spring', 'September')),
    passed_year INTEGER,
    passed_date TEXT,
    target_period TEXT CHECK (target_period IS NULL OR target_period IN ('Winter', 'Spring', 'September')),
    target_year INTEGER,
    failed_period TEXT CHECK (failed_period IS NULL OR failed_period IN ('Winter', 'Spring', 'September')),
    failed_year INTEGER,
    semester INTEGER CHECK (semester IS NULL OR (semester BETWEEN 1 AND 10)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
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

CREATE TABLE IF NOT EXISTS rewards (
    reward_key TEXT PRIMARY KEY,
    unlocked_at TEXT,
    progress REAL NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_sessions_date ON sessions(study_date);
CREATE INDEX IF NOT EXISTS idx_sessions_course ON sessions(course_id);
CREATE INDEX IF NOT EXISTS idx_sessions_period ON sessions(exam_period, exam_year);
"""


class DatabaseError(ValueError):
    """Validation or integrity error."""


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _row_to_course(row: sqlite3.Row) -> Course:
    keys = set(row.keys())
    passed_period = None
    if "passed_period" in keys and row["passed_period"]:
        passed_period = normalize_exam_period(row["passed_period"]) or row["passed_period"]
    target_period = None
    if "target_period" in keys and row["target_period"]:
        target_period = normalize_exam_period(row["target_period"]) or row["target_period"]
    failed_period = None
    if "failed_period" in keys and row["failed_period"]:
        failed_period = normalize_exam_period(row["failed_period"]) or row["failed_period"]
    return Course(
        id=row["id"],
        name=row["name"],
        color_hex=row["color_hex"],
        status=normalize_course_status(row["status"]),
        created_at=row["created_at"],
        passed_period=passed_period,
        passed_year=_optional_int(row["passed_year"]) if "passed_year" in keys else None,
        passed_date=_optional_text(row["passed_date"]) if "passed_date" in keys else None,
        target_period=target_period,
        target_year=_optional_int(row["target_year"]) if "target_year" in keys else None,
        failed_period=failed_period,
        failed_year=_optional_int(row["failed_year"]) if "failed_year" in keys else None,
        semester=_optional_int(row["semester"]) if "semester" in keys else None,
    )


def _row_to_session(row: sqlite3.Row) -> Session:
    keys = row.keys()
    period = normalize_exam_period(row["exam_period"]) or row["exam_period"]
    return Session(
        id=row["id"],
        course_id=row["course_id"],
        exam_period=period,
        exam_year=int(row["exam_year"]),
        study_date=row["study_date"],
        start_time=row["start_time"],
        end_time=row["end_time"],
        duration_hours=float(row["duration_hours"]),
        difficulty=int(row["difficulty"]),
        notes=row["notes"] or "",
        created_at=row["created_at"],
        course_name=row["course_name"] if "course_name" in keys else "",
        color_hex=row["color_hex"] if "color_hex" in keys else "",
    )


class Database:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.executescript(SCHEMA)
        self._migrate_legacy_locale()
        self._migrate_course_pass_status()
        self._migrate_course_semester()
        self._migrate_winter_exam_year()
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @property
    def connection(self) -> sqlite3.Connection:
        return self._conn

    def _table_sql(self, name: str) -> str:
        row = self._conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
            (name,),
        ).fetchone()
        return str(row["sql"] or "") if row else ""

    def _column_names(self, table: str) -> set[str]:
        rows = self._conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {str(row["name"]) for row in rows}

    def _migrate_legacy_locale(self) -> None:
        """Rewrite Greek CHECK constraints and stored labels to English keys."""
        courses_sql = self._table_sql("courses")
        sessions_sql = self._table_sql("sessions")
        needs_rebuild = ("Ενεργό" in courses_sql) or ("Χειμερινή" in sessions_sql)
        if needs_rebuild:
            self._rebuild_english_schema()
        courses_sql = self._table_sql("courses")
        if "Not passed yet" in courses_sql:
            self._conn.execute(
                "UPDATE courses SET status = 'Not passed yet' WHERE status IN ('Ενεργό', 'Active')"
            )
            self._conn.execute(
                "UPDATE courses SET status = 'Passed' WHERE status IN ('Περασμένο', 'Passed')"
            )
            if "'Retake'" in courses_sql:
                self._conn.execute(
                    "UPDATE courses SET status = 'Retake' WHERE status IN ('Επανεξέταση', 'Retake')"
                )
            else:
                self._conn.execute(
                    "UPDATE courses SET status = 'Not passed yet' WHERE status IN ('Επανεξέταση', 'Retake')"
                )
        else:
            self._conn.execute(
                "UPDATE courses SET status = 'Active' WHERE status = 'Ενεργό'"
            )
            self._conn.execute(
                "UPDATE courses SET status = 'Passed' WHERE status = 'Περασμένο'"
            )
            self._conn.execute(
                "UPDATE courses SET status = 'Retake' WHERE status = 'Επανεξέταση'"
            )
        self._conn.execute(
            "UPDATE sessions SET exam_period = 'Winter' WHERE exam_period = 'Χειμερινή'"
        )
        self._conn.execute(
            "UPDATE sessions SET exam_period = 'Spring' WHERE exam_period = 'Εαρινή'"
        )
        self._conn.execute(
            "UPDATE sessions SET exam_period = 'September' WHERE exam_period = 'Σεπτεμβρίου'"
        )

    def _rebuild_english_schema(self) -> None:
        self._conn.commit()
        self._conn.execute("PRAGMA foreign_keys = OFF")
        self._conn.executescript(
            """
            CREATE TABLE courses_en (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                color_hex TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('Not passed yet', 'Passed', 'Retake')),
                passed_period TEXT CHECK (passed_period IS NULL OR passed_period IN ('Winter', 'Spring', 'September')),
                passed_year INTEGER,
                passed_date TEXT,
                target_period TEXT CHECK (target_period IS NULL OR target_period IN ('Winter', 'Spring', 'September')),
                target_year INTEGER,
                failed_period TEXT CHECK (failed_period IS NULL OR failed_period IN ('Winter', 'Spring', 'September')),
                failed_year INTEGER,
                semester INTEGER CHECK (semester IS NULL OR (semester BETWEEN 1 AND 10)),
                created_at TEXT NOT NULL
            );
            CREATE TABLE sessions_en (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL REFERENCES courses_en(id) ON DELETE CASCADE,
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
            """
        )
        course_columns = self._column_names("courses")
        for row in self._conn.execute("SELECT * FROM courses").fetchall():
            self._conn.execute(
                """
                INSERT INTO courses_en (
                    id, name, color_hex, status, passed_period, passed_year, passed_date,
                    target_period, target_year, failed_period, failed_year, semester, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    row["name"],
                    row["color_hex"],
                    normalize_course_status(row["status"]),
                    row["passed_period"] if "passed_period" in course_columns else None,
                    row["passed_year"] if "passed_year" in course_columns else None,
                    row["passed_date"] if "passed_date" in course_columns else None,
                    row["target_period"] if "target_period" in course_columns else None,
                    row["target_year"] if "target_year" in course_columns else None,
                    row["failed_period"] if "failed_period" in course_columns else None,
                    row["failed_year"] if "failed_year" in course_columns else None,
                    row["semester"] if "semester" in course_columns else None,
                    row["created_at"],
                ),
            )
        for row in self._conn.execute("SELECT * FROM sessions").fetchall():
            period = normalize_exam_period(row["exam_period"]) or "Winter"
            self._conn.execute(
                """
                INSERT INTO sessions_en (
                    id, course_id, exam_period, exam_year, study_date, start_time, end_time,
                    duration_hours, difficulty, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    row["course_id"],
                    period,
                    row["exam_year"],
                    row["study_date"],
                    row["start_time"],
                    row["end_time"],
                    row["duration_hours"],
                    row["difficulty"],
                    row["notes"],
                    row["created_at"],
                ),
            )
        self._conn.execute("DROP TABLE sessions")
        self._conn.execute("DROP TABLE courses")
        self._conn.execute("ALTER TABLE courses_en RENAME TO courses")
        self._conn.execute("ALTER TABLE sessions_en RENAME TO sessions")
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_date ON sessions(study_date)"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_course ON sessions(course_id)"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_period ON sessions(exam_period, exam_year)"
        )
        self._conn.execute("PRAGMA foreign_keys = ON")

    def _migrate_course_pass_status(self) -> None:
        """Add pass/target/retake columns without rewriting existing Passed or Not passed values."""
        columns = self._column_names("courses")
        sql = self._table_sql("courses")
        needs_rebuild = (
            "passed_period" not in columns
            or "failed_period" not in columns
            or "Not passed yet" not in sql
            or "'Retake'" not in sql
            or "Active" in sql
        )
        if needs_rebuild:
            self._rebuild_course_pass_schema()
        self._conn.execute(
            "UPDATE courses SET status = 'Not passed yet' WHERE status IN ('Active', 'Ενεργό', 'Not passed')"
        )
        self._conn.execute(
            "UPDATE courses SET status = 'Passed' WHERE status IN ('Passed', 'Περασμένο')"
        )
        self._conn.execute(
            "UPDATE courses SET status = 'Retake' WHERE status IN ('Retake', 'Επανεξέταση')"
        )

    def _migrate_course_semester(self) -> None:
        """Add a nullable semester column without rewriting existing course rows."""
        columns = self._column_names("courses")
        if "semester" not in columns:
            self._conn.execute(
                "ALTER TABLE courses ADD COLUMN semester INTEGER "
                "CHECK (semester IS NULL OR (semester BETWEEN 1 AND 10))"
            )

    def _migrate_winter_exam_year(self) -> None:
        """Align Winter session years with the academic-year convention.

        Older Log dialog defaults copied the course target year, so a December
        session could be stored as Winter 2027 while the rest of that sitting
        was Winter 2026. When a Winter row is off by one from
        ``period_for_date(study_date)``, rewrite only that year. The update is
        idempotent and leaves Spring, September, and already-correct rows alone.
        """
        rows = self._conn.execute(
            "SELECT id, exam_year, study_date FROM sessions WHERE exam_period = 'Winter'"
        ).fetchall()
        for row in rows:
            _period, expected_year = period_for_date(row["study_date"])
            stored_year = int(row["exam_year"])
            if abs(stored_year - expected_year) != 1:
                continue
            self._conn.execute(
                "UPDATE sessions SET exam_year = ? WHERE id = ?",
                (expected_year, row["id"]),
            )

    def _rebuild_course_pass_schema(self) -> None:
        columns = self._column_names("courses")
        # PRAGMA foreign_keys is a no-op inside a transaction; commit first so
        # DROP TABLE courses cannot cascade-delete existing sessions.
        self._conn.commit()
        self._conn.execute("PRAGMA foreign_keys = OFF")
        self._conn.execute("DROP TABLE IF EXISTS courses_pass")
        self._conn.execute(
            """
            CREATE TABLE courses_pass (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                color_hex TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('Not passed yet', 'Passed', 'Retake')),
                passed_period TEXT CHECK (passed_period IS NULL OR passed_period IN ('Winter', 'Spring', 'September')),
                passed_year INTEGER,
                passed_date TEXT,
                target_period TEXT CHECK (target_period IS NULL OR target_period IN ('Winter', 'Spring', 'September')),
                target_year INTEGER,
                failed_period TEXT CHECK (failed_period IS NULL OR failed_period IN ('Winter', 'Spring', 'September')),
                failed_year INTEGER,
                semester INTEGER CHECK (semester IS NULL OR (semester BETWEEN 1 AND 10)),
                created_at TEXT NOT NULL
            )
            """
        )
        for row in self._conn.execute("SELECT * FROM courses").fetchall():
            status = normalize_course_status(row["status"])
            passed = is_course_passed(status)
            retake = is_course_retake(status)
            self._conn.execute(
                """
                INSERT INTO courses_pass (
                    id, name, color_hex, status, passed_period, passed_year, passed_date,
                    target_period, target_year, failed_period, failed_year, semester, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    row["name"],
                    row["color_hex"],
                    status,
                    (row["passed_period"] if "passed_period" in columns else None) if passed else None,
                    (row["passed_year"] if "passed_year" in columns else None) if passed else None,
                    (row["passed_date"] if "passed_date" in columns else None) if passed else None,
                    None if passed else (row["target_period"] if "target_period" in columns else None),
                    None if passed else (row["target_year"] if "target_year" in columns else None),
                    (row["failed_period"] if "failed_period" in columns else None) if retake else None,
                    (row["failed_year"] if "failed_year" in columns else None) if retake else None,
                    row["semester"] if "semester" in columns else None,
                    row["created_at"],
                ),
            )
        self._conn.execute("DROP TABLE courses")
        self._conn.execute("ALTER TABLE courses_pass RENAME TO courses")
        self._conn.commit()
        self._conn.execute("PRAGMA foreign_keys = ON")

    def _validate_course_fields(self, name: str, color_hex: str, status: str) -> tuple[str, str, str]:
        clean_name = (name or "").strip()
        if not clean_name:
            raise DatabaseError("Course name is required.")
        try:
            color = normalize_hex_color(color_hex)
        except ValueError as exc:
            raise DatabaseError("Colour must be a hexadecimal code in the form #RRGGBB.") from exc
        status_value = normalize_course_status(status)
        if status_value not in COURSE_STATUSES:
            raise DatabaseError("Invalid course status.")
        return clean_name, color, status_value

    def _validate_exam_year(self, year: Any, *, label: str) -> int:
        try:
            value = int(year)
        except (TypeError, ValueError) as exc:
            raise DatabaseError(f"The {label} must be an integer.") from exc
        if value < 1990 or value > 2100:
            raise DatabaseError(f"Invalid {label}.")
        return value

    def _validate_pass_fields(
        self,
        status: str,
        passed_period: str | None,
        passed_year: Any,
        passed_date: str | None,
        target_period: str | None,
        target_year: Any,
        failed_period: str | None = None,
        failed_year: Any = None,
    ) -> tuple[str | None, int | None, str | None, str | None, int | None, str | None, int | None]:
        if is_course_passed(status):
            period = normalize_exam_period(passed_period) if passed_period else None
            year = None if passed_year in (None, "") else self._validate_exam_year(passed_year, label="examination year")
            if period is not None and period not in EXAM_PERIODS:
                raise DatabaseError("Invalid examination period.")
            if (period is None) != (year is None):
                raise DatabaseError("A passed course needs both an examination period and a year.")
            date_value = _optional_text(passed_date)
            if date_value:
                try:
                    parse_iso_date(date_value)
                except Exception as exc:
                    raise DatabaseError("The pass date must use YYYY-MM-DD.") from exc
            return period, year, date_value, None, None, None, None

        period = normalize_exam_period(target_period) if target_period else None
        year = None if target_year in (None, "") else self._validate_exam_year(target_year, label="target year")
        if period is not None and period not in EXAM_PERIODS:
            raise DatabaseError("Invalid target examination period.")
        if (period is None) != (year is None):
            raise DatabaseError("Target period and year must be set together.")
        failed = None
        failed_year_value = None
        if is_course_retake(status):
            failed = normalize_exam_period(failed_period) if failed_period else None
            failed_year_value = (
                None if failed_year in (None, "") else self._validate_exam_year(failed_year, label="unsuccessful examination year")
            )
            if failed is not None and failed not in EXAM_PERIODS:
                raise DatabaseError("Invalid unsuccessful examination period.")
            if (failed is None) != (failed_year_value is None):
                raise DatabaseError("The unsuccessful sitting needs both a period and a year.")
        return None, None, None, period, year, failed, failed_year_value

    def _validate_semester(self, value: Any) -> int | None:
        try:
            return normalize_semester(value)
        except ValueError as exc:
            raise DatabaseError("Semester must be an integer from 1 to 10.") from exc

    def _validate_session_fields(
        self,
        course_id: int,
        exam_period: str,
        exam_year: int,
        study_date: str,
        start_time: str,
        end_time: str,
        difficulty: int,
        notes: str,
    ) -> dict[str, Any]:
        if self.get_course(course_id) is None:
            raise DatabaseError("The course does not exist.")
        period = normalize_exam_period(exam_period)
        if period not in EXAM_PERIODS:
            raise DatabaseError("Invalid examination period.")
        try:
            year = int(exam_year)
        except (TypeError, ValueError) as exc:
            raise DatabaseError("The year must be an integer.") from exc
        if year < 1990 or year > 2100:
            raise DatabaseError("Invalid examination year.")
        parse_iso_date(study_date)
        hours = duration_hours(start_time, end_time)
        try:
            diff = int(difficulty)
        except (TypeError, ValueError) as exc:
            raise DatabaseError("Difficulty must be an integer from 1 to 4.") from exc
        if diff not in DIFFICULTY_LABELS:
            raise DatabaseError("Difficulty must be an integer from 1 to 4.")
        return {
            "course_id": int(course_id),
            "exam_period": period,
            "exam_year": year,
            "study_date": study_date,
            "start_time": start_time,
            "end_time": end_time,
            "duration_hours": hours,
            "difficulty": diff,
            "notes": (notes or "").strip(),
        }

    def add_course(
        self,
        name: str,
        color_hex: str | None = None,
        status: str = DEFAULT_COURSE_STATUS,
        *,
        passed_period: str | None = None,
        passed_year: int | None = None,
        passed_date: str | None = None,
        target_period: str | None = None,
        target_year: int | None = None,
        failed_period: str | None = None,
        failed_year: int | None = None,
        semester: int | None = None,
    ) -> Course:
        existing = self.list_courses()
        color = color_hex or next_palette_color(course.color_hex for course in existing)
        clean_name, color, status = self._validate_course_fields(name, color, status)
        semester_value = self._validate_semester(semester)
        (
            passed_period,
            passed_year,
            passed_date,
            target_period,
            target_year,
            failed_period,
            failed_year,
        ) = self._validate_pass_fields(
            status,
            passed_period,
            passed_year,
            passed_date,
            target_period,
            target_year,
            failed_period,
            failed_year,
        )
        if self._name_taken(clean_name):
            raise DatabaseError("A course with this name already exists.")
        try:
            cur = self._conn.execute(
                """
                INSERT INTO courses (
                    name, color_hex, status, passed_period, passed_year, passed_date,
                    target_period, target_year, failed_period, failed_year, semester, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_name,
                    color,
                    status,
                    passed_period,
                    passed_year,
                    passed_date,
                    target_period,
                    target_year,
                    failed_period,
                    failed_year,
                    semester_value,
                    now_iso(),
                ),
            )
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DatabaseError("A course with this name already exists.") from exc
        course = self.get_course(int(cur.lastrowid))
        assert course is not None
        return course

    def update_course(
        self,
        course_id: int,
        *,
        name: str | None = None,
        color_hex: str | None = None,
        status: str | None = None,
        passed_period: Any = ...,
        passed_year: Any = ...,
        passed_date: Any = ...,
        target_period: Any = ...,
        target_year: Any = ...,
        failed_period: Any = ...,
        failed_year: Any = ...,
        semester: Any = ...,
    ) -> Course:
        current = self.get_course(course_id)
        if current is None:
            raise DatabaseError("The course does not exist.")
        clean_name, color, status_value = self._validate_course_fields(
            name if name is not None else current.name,
            color_hex if color_hex is not None else current.color_hex,
            status if status is not None else current.status,
        )
        next_passed_period = current.passed_period if passed_period is ... else passed_period
        next_passed_year = current.passed_year if passed_year is ... else passed_year
        next_passed_date = current.passed_date if passed_date is ... else passed_date
        next_target_period = current.target_period if target_period is ... else target_period
        next_target_year = current.target_year if target_year is ... else target_year
        next_failed_period = current.failed_period if failed_period is ... else failed_period
        next_failed_year = current.failed_year if failed_year is ... else failed_year
        next_semester = current.semester if semester is ... else self._validate_semester(semester)
        (
            next_passed_period,
            next_passed_year,
            next_passed_date,
            next_target_period,
            next_target_year,
            next_failed_period,
            next_failed_year,
        ) = self._validate_pass_fields(
            status_value,
            next_passed_period,
            next_passed_year,
            next_passed_date,
            next_target_period,
            next_target_year,
            next_failed_period,
            next_failed_year,
        )
        if self._name_taken(clean_name, exclude_id=course_id):
            raise DatabaseError("A course with this name already exists.")
        try:
            self._conn.execute(
                """
                UPDATE courses SET
                    name = ?, color_hex = ?, status = ?,
                    passed_period = ?, passed_year = ?, passed_date = ?,
                    target_period = ?, target_year = ?,
                    failed_period = ?, failed_year = ?,
                    semester = ?
                WHERE id = ?
                """,
                (
                    clean_name,
                    color,
                    status_value,
                    next_passed_period,
                    next_passed_year,
                    next_passed_date,
                    next_target_period,
                    next_target_year,
                    next_failed_period,
                    next_failed_year,
                    next_semester,
                    course_id,
                ),
            )
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DatabaseError("A course with this name already exists.") from exc
        updated = self.get_course(course_id)
        assert updated is not None
        return updated

    def delete_course(self, course_id: int) -> None:
        if self.get_course(course_id) is None:
            raise DatabaseError("The course does not exist.")
        self._conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
        self._conn.commit()

    def get_course(self, course_id: int) -> Course | None:
        row = self._conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
        return _row_to_course(row) if row else None

    def _name_taken(self, name: str, exclude_id: int | None = None) -> bool:
        needle = name.casefold()
        for course in self.list_courses():
            if exclude_id is not None and course.id == exclude_id:
                continue
            if course.name.casefold() == needle:
                return True
        return False

    def get_course_by_name(self, name: str) -> Course | None:
        needle = (name or "").strip().casefold()
        for course in self.list_courses():
            if course.name.casefold() == needle:
                return course
        return None

    def list_courses(self) -> list[Course]:
        rows = self._conn.execute("SELECT * FROM courses ORDER BY name COLLATE NOCASE").fetchall()
        return [_row_to_course(row) for row in rows]

    def add_session(
        self,
        course_id: int,
        exam_period: str,
        exam_year: int,
        study_date: str,
        start_time: str,
        end_time: str,
        difficulty: int,
        notes: str = "",
    ) -> Session:
        fields = self._validate_session_fields(
            course_id, exam_period, exam_year, study_date, start_time, end_time, difficulty, notes
        )
        cur = self._conn.execute(
            """
            INSERT INTO sessions (
                course_id, exam_period, exam_year, study_date, start_time, end_time,
                duration_hours, difficulty, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fields["course_id"],
                fields["exam_period"],
                fields["exam_year"],
                fields["study_date"],
                fields["start_time"],
                fields["end_time"],
                fields["duration_hours"],
                fields["difficulty"],
                fields["notes"],
                now_iso(),
            ),
        )
        self._conn.commit()
        session = self.get_session(int(cur.lastrowid))
        assert session is not None
        return session

    def update_session(
        self,
        session_id: int,
        *,
        course_id: int | None = None,
        exam_period: str | None = None,
        exam_year: int | None = None,
        study_date: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        difficulty: int | None = None,
        notes: str | None = None,
    ) -> Session:
        current = self.get_session(session_id)
        if current is None:
            raise DatabaseError("The session does not exist.")
        fields = self._validate_session_fields(
            course_id if course_id is not None else current.course_id,
            exam_period if exam_period is not None else current.exam_period,
            exam_year if exam_year is not None else current.exam_year,
            study_date if study_date is not None else current.study_date,
            start_time if start_time is not None else current.start_time,
            end_time if end_time is not None else current.end_time,
            difficulty if difficulty is not None else current.difficulty,
            notes if notes is not None else current.notes,
        )
        self._conn.execute(
            """
            UPDATE sessions SET
                course_id = ?, exam_period = ?, exam_year = ?, study_date = ?,
                start_time = ?, end_time = ?, duration_hours = ?, difficulty = ?, notes = ?
            WHERE id = ?
            """,
            (
                fields["course_id"],
                fields["exam_period"],
                fields["exam_year"],
                fields["study_date"],
                fields["start_time"],
                fields["end_time"],
                fields["duration_hours"],
                fields["difficulty"],
                fields["notes"],
                session_id,
            ),
        )
        self._conn.commit()
        updated = self.get_session(session_id)
        assert updated is not None
        return updated

    def delete_session(self, session_id: int) -> None:
        if self.get_session(session_id) is None:
            raise DatabaseError("The session does not exist.")
        self._conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        self._conn.commit()

    def get_session(self, session_id: int) -> Session | None:
        row = self._conn.execute(
            """
            SELECT s.*, c.name AS course_name, c.color_hex AS color_hex
            FROM sessions s
            JOIN courses c ON c.id = s.course_id
            WHERE s.id = ?
            """,
            (session_id,),
        ).fetchone()
        return _row_to_session(row) if row else None

    def find_overlapping_sessions(
        self,
        study_date: str,
        start_time: str,
        end_time: str,
        *,
        exclude_id: int | None = None,
    ) -> list[Session]:
        """Return sessions on the same date whose interval overlaps the given range."""
        parse_iso_date(study_date)
        start_m = minutes_from_midnight(start_time)
        end_m = minutes_from_midnight(end_time)
        overlaps: list[Session] = []
        for session in self.list_sessions(study_date=study_date):
            if exclude_id is not None and session.id == exclude_id:
                continue
            other_start = minutes_from_midnight(session.start_time)
            other_end = minutes_from_midnight(session.end_time)
            if start_m < other_end and other_start < end_m:
                overlaps.append(session)
        return overlaps

    def list_sessions(
        self,
        *,
        course_id: int | None = None,
        exam_period: str | None = None,
        exam_year: int | None = None,
        study_date: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[Session]:
        clauses: list[str] = []
        params: list[Any] = []
        if course_id is not None:
            clauses.append("s.course_id = ?")
            params.append(course_id)
        period = normalize_exam_period(exam_period) if exam_period else None
        if period and not is_all_periods(period):
            clauses.append("s.exam_period = ?")
            params.append(period)
        if exam_year is not None:
            clauses.append("s.exam_year = ?")
            params.append(int(exam_year))
        if study_date is not None:
            clauses.append("s.study_date = ?")
            params.append(study_date)
        if date_from is not None:
            clauses.append("s.study_date >= ?")
            params.append(date_from)
        if date_to is not None:
            clauses.append("s.study_date <= ?")
            params.append(date_to)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._conn.execute(
            f"""
            SELECT s.*, c.name AS course_name, c.color_hex AS color_hex
            FROM sessions s
            JOIN courses c ON c.id = s.course_id
            {where}
            ORDER BY s.study_date ASC, s.start_time ASC, s.id ASC
            """,
            params,
        ).fetchall()
        return [_row_to_session(row) for row in rows]

    def exam_years(self) -> list[int]:
        rows = self._conn.execute(
            "SELECT DISTINCT exam_year FROM sessions ORDER BY exam_year DESC"
        ).fetchall()
        years = [int(row["exam_year"]) for row in rows]
        return years

    def course_hours(
        self,
        course_id: int,
        exam_period: str | None = None,
        exam_year: int | None = None,
    ) -> float:
        sessions = self.list_sessions(
            course_id=course_id, exam_period=exam_period, exam_year=exam_year
        )
        return round(sum(s.duration_hours for s in sessions), 2)

    def course_period_history(self, course_id: int) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT exam_period, exam_year,
                   SUM(duration_hours) AS hours,
                   COUNT(*) AS sessions,
                   COUNT(DISTINCT study_date) AS days
            FROM sessions
            WHERE course_id = ?
            GROUP BY exam_period, exam_year
            ORDER BY exam_year ASC,
                     CASE exam_period
                        WHEN 'Winter' THEN 1
                        WHEN 'Spring' THEN 2
                        ELSE 3
                     END
            """,
            (course_id,),
        ).fetchall()
        return [
            {
                "exam_period": normalize_exam_period(row["exam_period"]) or row["exam_period"],
                "exam_year": int(row["exam_year"]),
                "hours": float(row["hours"] or 0),
                "sessions": int(row["sessions"] or 0),
                "days": int(row["days"] or 0),
            }
            for row in rows
        ]

    def _prepare_import_course(
        self,
        course: Any,
        *,
        used_colors: list[str],
        used_names: set[str],
    ) -> dict[str, Any]:
        if not isinstance(course, dict):
            raise DatabaseError("Each backup course must be an object.")
        if "name" not in course:
            raise DatabaseError("Each backup course needs a name.")
        color = course.get("color_hex") or next_palette_color(used_colors)
        clean_name, color, status = self._validate_course_fields(
            course.get("name", ""),
            color,
            course.get("status", DEFAULT_COURSE_STATUS),
        )
        if clean_name.casefold() in used_names:
            raise DatabaseError("A course with this name already exists.")
        semester_value = self._validate_semester(course.get("semester"))
        (
            passed_period,
            passed_year,
            passed_date,
            target_period,
            target_year,
            failed_period,
            failed_year,
        ) = self._validate_pass_fields(
            status,
            course.get("passed_period"),
            course.get("passed_year"),
            course.get("passed_date"),
            course.get("target_period"),
            course.get("target_year"),
            course.get("failed_period"),
            course.get("failed_year"),
        )
        original_id = None
        if "id" in course and course["id"] not in (None, ""):
            try:
                original_id = int(course["id"])
            except (TypeError, ValueError) as exc:
                raise DatabaseError("Each backup course id must be an integer.") from exc
        used_names.add(clean_name.casefold())
        used_colors.append(color)
        return {
            "original_id": original_id,
            "name": clean_name,
            "color_hex": color,
            "status": status,
            "passed_period": passed_period,
            "passed_year": passed_year,
            "passed_date": passed_date,
            "target_period": target_period,
            "target_year": target_year,
            "failed_period": failed_period,
            "failed_year": failed_year,
            "semester": semester_value,
        }

    def _prepare_import_session(
        self,
        session: Any,
        *,
        known_course_ids: set[int] | None,
    ) -> dict[str, Any]:
        if not isinstance(session, dict):
            raise DatabaseError("Each backup session must be an object.")
        try:
            course_id = int(session["course_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise DatabaseError("Each backup session needs a course id.") from exc
        if known_course_ids is not None and course_id not in known_course_ids:
            raise DatabaseError("A backup session refers to a course that is not in the backup.")
        period = normalize_exam_period(session.get("exam_period"))
        if period not in EXAM_PERIODS:
            raise DatabaseError("Invalid examination period.")
        try:
            year = int(session.get("exam_year"))
        except (TypeError, ValueError) as exc:
            raise DatabaseError("The year must be an integer.") from exc
        if year < 1990 or year > 2100:
            raise DatabaseError("Invalid examination year.")
        study_date = session.get("study_date")
        parse_iso_date(study_date)
        start_time = session.get("start_time")
        end_time = session.get("end_time")
        hours = duration_hours(start_time, end_time)
        try:
            diff = int(session.get("difficulty"))
        except (TypeError, ValueError) as exc:
            raise DatabaseError("Difficulty must be an integer from 1 to 4.") from exc
        if diff not in DIFFICULTY_LABELS:
            raise DatabaseError("Difficulty must be an integer from 1 to 4.")
        return {
            "course_id": course_id,
            "exam_period": period,
            "exam_year": year,
            "study_date": study_date,
            "start_time": start_time,
            "end_time": end_time,
            "duration_hours": hours,
            "difficulty": diff,
            "notes": (session.get("notes") or "").strip(),
        }

    def _prepare_import_reward(self, reward: Any) -> dict[str, Any]:
        if not isinstance(reward, dict):
            raise DatabaseError("Each backup reward must be an object.")
        reward_key = str(reward.get("reward_key") or "").strip()
        if not reward_key:
            raise DatabaseError("Each backup reward needs a reward key.")
        try:
            progress = float(reward.get("progress") or 0)
        except (TypeError, ValueError) as exc:
            raise DatabaseError("Reward progress must be a number.") from exc
        unlocked_at = reward.get("unlocked_at")
        if unlocked_at is not None:
            unlocked_at = str(unlocked_at)
        return {
            "reward_key": reward_key,
            "unlocked_at": unlocked_at,
            "progress": progress,
        }

    def _prepare_replace_all(
        self,
        courses: Iterable[dict[str, Any]],
        sessions: Iterable[dict[str, Any]],
        rewards: Iterable[dict[str, Any]] | None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        prepared_courses: list[dict[str, Any]] = []
        used_colors: list[str] = []
        used_names: set[str] = set()
        original_ids: set[int] = set()
        courses_have_ids = True
        for course in courses:
            prepared = self._prepare_import_course(
                course, used_colors=used_colors, used_names=used_names
            )
            prepared_courses.append(prepared)
            if prepared["original_id"] is None:
                courses_have_ids = False
            else:
                original_ids.add(int(prepared["original_id"]))
        known_course_ids = original_ids if prepared_courses and courses_have_ids else None
        prepared_sessions = [
            self._prepare_import_session(session, known_course_ids=known_course_ids)
            for session in sessions
        ]
        prepared_rewards = [self._prepare_import_reward(reward) for reward in (rewards or [])]
        return prepared_courses, prepared_sessions, prepared_rewards

    def _insert_course_row(self, course: dict[str, Any]) -> int:
        try:
            cur = self._conn.execute(
                """
                INSERT INTO courses (
                    name, color_hex, status, passed_period, passed_year, passed_date,
                    target_period, target_year, failed_period, failed_year, semester, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    course["name"],
                    course["color_hex"],
                    course["status"],
                    course["passed_period"],
                    course["passed_year"],
                    course["passed_date"],
                    course["target_period"],
                    course["target_year"],
                    course["failed_period"],
                    course["failed_year"],
                    course["semester"],
                    now_iso(),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DatabaseError("A course with this name already exists.") from exc
        return int(cur.lastrowid)

    def _insert_session_row(self, session: dict[str, Any]) -> None:
        self._conn.execute(
            """
            INSERT INTO sessions (
                course_id, exam_period, exam_year, study_date, start_time, end_time,
                duration_hours, difficulty, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["course_id"],
                session["exam_period"],
                session["exam_year"],
                session["study_date"],
                session["start_time"],
                session["end_time"],
                session["duration_hours"],
                session["difficulty"],
                session["notes"],
                now_iso(),
            ),
        )

    def _upsert_reward_row(self, reward_key: str, unlocked_at: str | None, progress: float) -> None:
        self._conn.execute(
            """
            INSERT INTO rewards (reward_key, unlocked_at, progress)
            VALUES (?, ?, ?)
            ON CONFLICT(reward_key) DO UPDATE SET
                unlocked_at = COALESCE(rewards.unlocked_at, excluded.unlocked_at),
                progress = excluded.progress
            """,
            (reward_key, unlocked_at, float(progress)),
        )

    def replace_all(
        self,
        courses: Iterable[dict[str, Any]],
        sessions: Iterable[dict[str, Any]],
        rewards: Iterable[dict[str, Any]] | None = None,
    ) -> None:
        prepared_courses, prepared_sessions, prepared_rewards = self._prepare_replace_all(
            courses, sessions, rewards
        )
        try:
            self._conn.execute("DELETE FROM sessions")
            self._conn.execute("DELETE FROM courses")
            self._conn.execute("DELETE FROM rewards")
            id_map: dict[int, int] = {}
            for course in prepared_courses:
                created_id = self._insert_course_row(course)
                if course["original_id"] is not None:
                    id_map[int(course["original_id"])] = created_id
            for session in prepared_sessions:
                original_course_id = int(session["course_id"])
                mapped = id_map.get(original_course_id, original_course_id)
                if self.get_course(mapped) is None:
                    raise DatabaseError("The course does not exist.")
                payload = dict(session)
                payload["course_id"] = mapped
                self._insert_session_row(payload)
            for reward in prepared_rewards:
                self._upsert_reward_row(
                    reward["reward_key"],
                    reward["unlocked_at"],
                    reward["progress"],
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    def upsert_reward(self, reward_key: str, unlocked_at: str | None, progress: float) -> None:
        self._upsert_reward_row(reward_key, unlocked_at, progress)
        self._conn.commit()

    def list_reward_rows(self) -> dict[str, dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM rewards").fetchall()
        return {
            row["reward_key"]: {
                "reward_key": row["reward_key"],
                "unlocked_at": row["unlocked_at"],
                "progress": float(row["progress"] or 0),
            }
            for row in rows
        }

    def backup_to(self, destination: str | Path) -> Path:
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(dest)) as target:
            self._conn.backup(target)
        return dest
