"""Κοινά fixtures δοκιμών."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from studytracker.database import Database


@pytest.fixture()
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "test.db")
    yield database
    database.close()


@pytest.fixture()
def populated(db: Database) -> Database:
    transport = db.add_course("Φαινόμενα Μεταφοράς 2", "#3D7A5E", "Ενεργό")
    thermo = db.add_course("Θερμοδυναμική", "#8F3D4C", "Ενεργό")
    organic = db.add_course("Οργανική Χημεία", "#3B628F", "Επανεξέταση")
    db.add_session(transport.id, "Χειμερινή", 2026, "2026-10-06", "09:00", "11:30", 3, "Ορμή")
    db.add_session(thermo.id, "Χειμερινή", 2026, "2026-10-06", "17:00", "19:00", 2, "Rankine")
    db.add_session(organic.id, "Χειμερινή", 2026, "2026-10-08", "10:00", "13:00", 4, "SN1")
    db.add_session(organic.id, "Εαρινή", 2026, "2026-05-12", "09:00", "12:00", 3, "NMR")
    db.add_session(transport.id, "Χειμερινή", 2026, "2026-10-07", "18:00", "20:00", 2, "Reynolds")
    return db
