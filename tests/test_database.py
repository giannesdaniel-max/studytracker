"""CRUD μαθημάτων και συνεδριών."""

from __future__ import annotations

import pytest

from studytracker.database import Database, DatabaseError


def test_empty_database_starts_clean(db: Database) -> None:
    assert db.list_courses() == []
    assert db.list_sessions() == []


def test_course_crud(db: Database) -> None:
    course = db.add_course("Θερμοδυναμική", "#8F3D4C", "Ενεργό")
    assert course.id > 0
    assert db.get_course(course.id).name == "Θερμοδυναμική"
    updated = db.update_course(course.id, status="Περασμένο", name="Θερμοδυναμική Ι")
    assert updated.status == "Περασμένο"
    assert updated.name == "Θερμοδυναμική Ι"
    db.delete_course(course.id)
    assert db.get_course(course.id) is None


def test_duplicate_course_name_rejected(db: Database) -> None:
    db.add_course("Οργανική Χημεία", "#3B628F")
    with pytest.raises(DatabaseError):
        db.add_course("οργανική χημεία", "#B0883E")


def test_session_crud_and_duration(db: Database) -> None:
    course = db.add_course("Κινητική Αντιδράσεων", "#B0883E")
    session = db.add_session(
        course.id, "Χειμερινή", 2026, "2026-11-03", "09:00", "11:30", 3, "PFR"
    )
    assert session.duration_hours == 2.5
    edited = db.update_session(session.id, end_time="12:00", notes="PFR και CSTR")
    assert edited.duration_hours == 3.0
    assert edited.notes == "PFR και CSTR"
    db.delete_session(session.id)
    assert db.get_session(session.id) is None


def test_session_requires_existing_course(db: Database) -> None:
    with pytest.raises(DatabaseError):
        db.add_session(99, "Χειμερινή", 2026, "2026-11-03", "09:00", "10:00", 1)


def test_delete_course_cascades_sessions(db: Database) -> None:
    course = db.add_course("Φυσικές Διεργασίες", "#724D82")
    db.add_session(course.id, "Εαρινή", 2026, "2026-05-10", "09:00", "10:00", 1)
    db.delete_course(course.id)
    assert db.list_sessions() == []
