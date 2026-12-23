"""Εξαγωγή, εισαγωγή και ασφαλές CSV."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from studytracker.database import Database
from studytracker.rewards import evaluate_rewards

CSV_HEADERS = (
    "ημερομηνια",
    "μαθημα",
    "εξεταστικη",
    "ετος",
    "εναρξη",
    "ληξη",
    "ωρες",
    "δυσκολια",
    "σημειωσεις",
)

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


def export_payload(db: Database) -> dict[str, Any]:
    evaluate_rewards(db, persist=True)
    return {
        "version": 1,
        "exported_at": datetime.now().replace(microsecond=0).isoformat(sep=" "),
        "courses": [course.to_dict() for course in db.list_courses()],
        "sessions": [session.to_dict() for session in db.list_sessions()],
        "rewards": list(db.list_reward_rows().values()),
    }


def export_json(db: Database, destination: str | Path) -> Path:
    path = Path(destination)
    path.write_text(
        json.dumps(export_payload(db), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def export_csv(db: Database, destination: str | Path) -> Path:
    path = Path(destination)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADERS)
        for session in db.list_sessions():
            writer.writerow(
                [
                    sanitize_csv_cell(session.study_date),
                    sanitize_csv_cell(session.course_name),
                    sanitize_csv_cell(session.exam_period),
                    sanitize_csv_cell(session.exam_year),
                    sanitize_csv_cell(session.start_time),
                    sanitize_csv_cell(session.end_time),
                    sanitize_csv_cell(f"{session.duration_hours:.1f}"),
                    sanitize_csv_cell(session.difficulty),
                    sanitize_csv_cell(session.notes),
                ]
            )
    return path


def import_json(db: Database, source: str | Path) -> None:
    payload = json.loads(Path(source).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Το αρχείο αντιγράφου δεν είναι έγκυρο.")
    courses = payload.get("courses")
    sessions = payload.get("sessions")
    if not isinstance(courses, list) or not isinstance(sessions, list):
        raise ValueError("Το αντίγραφο πρέπει να περιέχει μαθήματα και συνεδρίες.")
    db.replace_all(courses, sessions, payload.get("rewards") or [])
    evaluate_rewards(db, persist=True)


def backup_sqlite(db: Database, destination: str | Path) -> Path:
    return db.backup_to(destination)
