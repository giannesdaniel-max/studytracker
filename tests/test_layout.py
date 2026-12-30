"""Half-screen and compact-window layout checks."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from studytracker.database import Database
from studytracker.demo_data import seed_demo
from studytracker.sittings import period_for_date
from studytracker.ui.dialogs import CourseDialog, SessionDialog
from studytracker.ui.main_window import MainWindow
from studytracker.ui.theme import apply_theme

WINDOW_SIZES = ((640, 600), (960, 1040))


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


def _assert_fits(widget, width: int, height: int) -> None:
    hint = widget.minimumSizeHint()
    assert hint.width() <= width, f"{widget.__class__.__name__} min width {hint.width()} > {width}"
    assert hint.height() <= height, f"{widget.__class__.__name__} min height {hint.height()} > {height}"


@pytest.mark.parametrize("width,height", WINDOW_SIZES)
def test_main_pages_fit_half_screen_and_compact_windows(qapp, tmp_path: Path, width: int, height: int) -> None:
    db = Database(tmp_path / f"layout-{width}x{height}.db")
    seed_demo(db)
    window = MainWindow(db)
    window.resize(width, height)
    window.show()
    qapp.processEvents()
    _assert_fits(window, width, height)

    pages = {
        "Overview": window.overview,
        "Courses": window.courses,
        "Plan": window.plan,
        "Rewards": window.rewards,
        "Data": window.data,
    }
    for name, page in pages.items():
        window.show_page(name)
        qapp.processEvents()
        _assert_fits(window, width, height)
        page_hint = page.minimumSizeHint()
        assert page_hint.width() <= width, f"{name} min width {page_hint.width()} > {width}"

    organic = db.get_course_by_name("Organic Chemistry")
    assert organic is not None
    window.open_course(organic.id)
    qapp.processEvents()
    _assert_fits(window, width, height)
    detail_hint = window.course_detail.minimumSizeHint()
    assert detail_hint.width() <= width

    window.close()
    db.close()


@pytest.mark.parametrize("width,height", WINDOW_SIZES)
def test_dialogs_fit_compact_windows(qapp, tmp_path: Path, width: int, height: int) -> None:
    db = Database(tmp_path / f"dialogs-{width}x{height}.db")
    course = db.add_course("Thermodynamics", "#8F3D4C", target_period="Winter", target_year=2026)
    session_dialog = SessionDialog(db, preset_course_id=course.id, preset_date="2026-12-30")
    session_dialog.resize(min(width, 560), min(height, 540))
    session_dialog.show()
    qapp.processEvents()
    _assert_fits(session_dialog, width, height)
    session_dialog.close()

    course_dialog = CourseDialog()
    course_dialog.resize(min(width, 560), min(height, 560))
    course_dialog.show()
    qapp.processEvents()
    _assert_fits(course_dialog, width, height)
    course_dialog.close()
    db.close()


def test_overview_year_defaults_to_academic_year(qapp, tmp_path: Path, monkeypatch) -> None:
    from datetime import date

    class FrozenDate(date):
        @classmethod
        def today(cls):
            return date(2027, 1, 1)

    monkeypatch.setattr("studytracker.ui.overview.date", FrozenDate)
    db = Database(tmp_path / "overview-year.db")
    window = MainWindow(db)
    assert window.overview.current_year() == 2026
    assert period_for_date(date(2027, 1, 1)) == ("Winter", 2026)
    window.close()
    db.close()
