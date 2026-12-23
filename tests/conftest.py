"""Shared test fixtures."""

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
    transport = db.add_course("Transport Phenomena II", "#3D7A5E", "Active")
    thermo = db.add_course("Thermodynamics", "#8F3D4C", "Active")
    organic = db.add_course("Organic Chemistry", "#3B628F", "Retake")
    db.add_session(transport.id, "Winter", 2026, "2026-10-06", "09:00", "11:30", 3, "Momentum")
    db.add_session(thermo.id, "Winter", 2026, "2026-10-06", "17:00", "19:00", 2, "Rankine")
    db.add_session(organic.id, "Winter", 2026, "2026-10-08", "10:00", "13:00", 4, "SN1")
    db.add_session(organic.id, "Spring", 2026, "2026-05-12", "09:00", "12:00", 3, "NMR")
    db.add_session(transport.id, "Winter", 2026, "2026-10-07", "18:00", "20:00", 2, "Reynolds")
    return db
