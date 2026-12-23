"""Επίπεδο SQLite για μαθήματα, συνεδρίες και διακρίσεις."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from studytracker.constants import COURSE_STATUSES, DIFFICULTY_LABELS, EXAM_PERIODS, PALETTE_HEX
from studytracker.models import Course, Session
from studytracker.paths import default_db_path
from studytracker.timeutil import duration_hours, now_iso, parse_iso_date

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    color_hex TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Ενεργό', 'Περασμένο', 'Επανεξέταση')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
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
    """Σφάλμα επικύρωσης ή ακεραιότητας δεδομένων."""


def _row_to_course(row: sqlite3.Row) -> Course:
    return Course(
        id=row["id"],
        name=row["name"],
        color_hex=row["color_hex"],
        status=row["status"],
        created_at=row["created_at"],
    )


def _row_to_session(row: sqlite3.Row) -> Session:
    keys = row.keys()
    return Session(
        id=row["id"],
        course_id=row["course_id"],
        exam_period=row["exam_period"],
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
        self._conn.executescript(SCHEMA)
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

    def _validate_course_fields(self, name: str, color_hex: str, status: str) -> tuple[str, str, str]:
        clean_name = (name or "").strip()
        if not clean_name:
            raise DatabaseError("Το όνομα του μαθήματος είναι υποχρεωτικό.")
        color = (color_hex or "").strip()
        if not color.startswith("#") or len(color) not in (4, 7):
            raise DatabaseError("Το χρώμα πρέπει να είναι δεκαεξαδικός κωδικός.")
        if status not in COURSE_STATUSES:
            raise DatabaseError("Μη έγκυρη κατάσταση μαθήματος.")
        return clean_name, color.upper() if len(color) == 7 else color, status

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
            raise DatabaseError("Το μάθημα δεν υπάρχει.")
        if exam_period not in EXAM_PERIODS:
            raise DatabaseError("Μη έγκυρη εξεταστική περίοδος.")
        try:
            year = int(exam_year)
        except (TypeError, ValueError) as exc:
            raise DatabaseError("Το έτος πρέπει να είναι ακέραιος.") from exc
        if year < 1990 or year > 2100:
            raise DatabaseError("Μη έγκυρο έτος εξεταστικής.")
        parse_iso_date(study_date)
        hours = duration_hours(start_time, end_time)
        try:
            diff = int(difficulty)
        except (TypeError, ValueError) as exc:
            raise DatabaseError("Η δυσκολία πρέπει να είναι ακέραιος από 1 έως 4.") from exc
        if diff not in DIFFICULTY_LABELS:
            raise DatabaseError("Η δυσκολία πρέπει να είναι ακέραιος από 1 έως 4.")
        return {
            "course_id": int(course_id),
            "exam_period": exam_period,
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
        status: str = "Ενεργό",
    ) -> Course:
        existing = self.list_courses()
        color = color_hex or PALETTE_HEX[len(existing) % len(PALETTE_HEX)]
        clean_name, color, status = self._validate_course_fields(name, color, status)
        if self._name_taken(clean_name):
            raise DatabaseError("Υπάρχει ήδη μάθημα με αυτό το όνομα.")
        try:
            cur = self._conn.execute(
                "INSERT INTO courses (name, color_hex, status, created_at) VALUES (?, ?, ?, ?)",
                (clean_name, color, status, now_iso()),
            )
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DatabaseError("Υπάρχει ήδη μάθημα με αυτό το όνομα.") from exc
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
    ) -> Course:
        current = self.get_course(course_id)
        if current is None:
            raise DatabaseError("Το μάθημα δεν υπάρχει.")
        clean_name, color, status_value = self._validate_course_fields(
            name if name is not None else current.name,
            color_hex if color_hex is not None else current.color_hex,
            status if status is not None else current.status,
        )
        if self._name_taken(clean_name, exclude_id=course_id):
            raise DatabaseError("Υπάρχει ήδη μάθημα με αυτό το όνομα.")
        try:
            self._conn.execute(
                "UPDATE courses SET name = ?, color_hex = ?, status = ? WHERE id = ?",
                (clean_name, color, status_value, course_id),
            )
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DatabaseError("Υπάρχει ήδη μάθημα με αυτό το όνομα.") from exc
        updated = self.get_course(course_id)
        assert updated is not None
        return updated

    def delete_course(self, course_id: int) -> None:
        if self.get_course(course_id) is None:
            raise DatabaseError("Το μάθημα δεν υπάρχει.")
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
            raise DatabaseError("Η συνεδρία δεν υπάρχει.")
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
            raise DatabaseError("Η συνεδρία δεν υπάρχει.")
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
        if exam_period and exam_period != "Όλες":
            clauses.append("s.exam_period = ?")
            params.append(exam_period)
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
                        WHEN 'Χειμερινή' THEN 1
                        WHEN 'Εαρινή' THEN 2
                        ELSE 3
                     END
            """,
            (course_id,),
        ).fetchall()
        return [
            {
                "exam_period": row["exam_period"],
                "exam_year": int(row["exam_year"]),
                "hours": float(row["hours"] or 0),
                "sessions": int(row["sessions"] or 0),
                "days": int(row["days"] or 0),
            }
            for row in rows
        ]

    def replace_all(
        self,
        courses: Iterable[dict[str, Any]],
        sessions: Iterable[dict[str, Any]],
        rewards: Iterable[dict[str, Any]] | None = None,
    ) -> None:
        self._conn.execute("DELETE FROM sessions")
        self._conn.execute("DELETE FROM courses")
        self._conn.execute("DELETE FROM rewards")
        id_map: dict[int, int] = {}
        for course in courses:
            created = self.add_course(
                course["name"],
                course.get("color_hex"),
                course.get("status", "Ενεργό"),
            )
            if "id" in course:
                id_map[int(course["id"])] = created.id
        for session in sessions:
            original_course_id = int(session["course_id"])
            mapped = id_map.get(original_course_id, original_course_id)
            self.add_session(
                mapped,
                session["exam_period"],
                int(session["exam_year"]),
                session["study_date"],
                session["start_time"],
                session["end_time"],
                int(session["difficulty"]),
                session.get("notes", ""),
            )
        if rewards:
            for reward in rewards:
                self.upsert_reward(
                    reward["reward_key"],
                    reward.get("unlocked_at"),
                    float(reward.get("progress") or 0),
                )
        self._conn.commit()

    def upsert_reward(self, reward_key: str, unlocked_at: str | None, progress: float) -> None:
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
