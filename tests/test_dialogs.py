"""Automatic sitting suggestions in the course and session dialogs."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication

from studytracker.database import Database
from studytracker.ui.dialogs import CourseDialog, SessionDialog
from studytracker.ui.theme import apply_theme


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


def test_new_session_infers_sitting_from_date_and_course_target(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "session-infer.db")
    untitled = db.add_course("Materials Science", "#9A4C78", "Not passed yet")
    targeted = db.add_course(
        "Thermodynamics",
        "#8F3D4C",
        "Not passed yet",
        target_period="Winter",
        target_year=2027,
    )
    today = date(2026, 12, 24)

    dated = SessionDialog(
        db,
        preset_course_id=untitled.id,
        preset_date="2026-12-20",
        today=today,
    )
    payload = dated.payload()
    assert payload["exam_period"] == "Winter"
    assert payload["exam_year"] == 2026
    assert "Filled automatically from the study date" in dated.period_hint.text()
    dated.close()

    targeted_dialog = SessionDialog(
        db,
        preset_course_id=targeted.id,
        preset_date="2026-05-12",
        today=today,
    )
    payload = targeted_dialog.payload()
    assert payload["exam_period"] == "Spring"
    assert payload["exam_year"] == 2026
    assert "Filled automatically from the study date" in targeted_dialog.period_hint.text()
    assert "course target sitting" in targeted_dialog.period_hint.text()
    targeted_dialog.period_combo.setCurrentText("Winter")
    targeted_dialog.year_spin.setValue(2026)
    targeted_dialog.date_edit.setDate(QDate(2026, 5, 20))
    qapp.processEvents()
    kept = targeted_dialog.payload()
    assert kept["exam_period"] == "Winter"
    assert kept["exam_year"] == 2026
    assert "You can keep the value you chose" in targeted_dialog.period_hint.text()
    targeted_dialog.close()
    db.close()


def test_session_defaults_for_december_january_and_february(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "session-winter.db")
    course = db.add_course(
        "Thermodynamics",
        "#8F3D4C",
        "Not passed yet",
        target_period="Winter",
        target_year=2027,
    )
    for study_date in ("2026-12-30", "2027-01-01", "2027-02-10"):
        dialog = SessionDialog(
            db,
            preset_course_id=course.id,
            preset_date=study_date,
            today=date(2026, 12, 30),
        )
        payload = dialog.payload()
        assert payload["exam_period"] == "Winter"
        assert payload["exam_year"] == 2026
        dialog.close()
    db.close()


def test_editing_session_keeps_saved_sitting(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "session-edit.db")
    course = db.add_course(
        "Thermodynamics",
        "#8F3D4C",
        "Not passed yet",
        target_period="Winter",
        target_year=2027,
    )
    session = db.add_session(course.id, "Winter", 2026, "2026-12-20", "09:00", "11:00", 2)
    dialog = SessionDialog(db, session=session, today=date(2026, 12, 24))
    payload = dialog.payload()
    assert payload["exam_period"] == "Winter"
    assert payload["exam_year"] == 2026
    assert "course target sitting is Winter 2027" in dialog.period_hint.text()
    dialog.close()
    stored = db.get_session(session.id)
    assert stored is not None
    assert stored.exam_year == 2026
    db.close()


def test_pass_date_fills_passed_sitting_and_keeps_override(qapp) -> None:
    dialog = CourseDialog(
        title="Edit course",
        name="Physical Separations",
        status="Not passed yet",
        target_period="Spring",
        target_year=2026,
        today=date(2026, 12, 24),
    )
    dialog.status_combo.setCurrentText("Passed")
    qapp.processEvents()
    payload = dialog.values()
    assert payload["passed_period"] == "Spring"
    assert payload["passed_year"] == 2026
    assert "previous target sitting" in dialog.passed_hint.text()
    assert "will be cleared" in dialog.passed_clear_hint.text()

    dialog.passed_date_check.setChecked(True)
    dialog.passed_date_edit.setDate(QDate(2026, 6, 18))
    qapp.processEvents()
    payload = dialog.values()
    assert payload["passed_period"] == "Spring"
    assert payload["passed_year"] == 2026
    assert payload["passed_date"] == "2026-06-18"
    assert "pass date" in dialog.passed_hint.text()

    dialog.passed_period_combo.setCurrentText("September")
    dialog.passed_year_spin.setValue(2026)
    dialog.passed_date_edit.setDate(QDate(2026, 6, 20))
    qapp.processEvents()
    kept = dialog.values()
    assert kept["passed_period"] == "September"
    assert kept["passed_year"] == 2026
    dialog.close()


def test_retake_dialog_suggests_rule_targets(qapp) -> None:
    dialog = CourseDialog(
        title="Edit course",
        name="Organic Chemistry",
        status="Not passed yet",
        target_period="Winter",
        target_year=2026,
        today=date(2026, 12, 24),
    )
    dialog.status_combo.setCurrentText("Retake")
    qapp.processEvents()
    payload = dialog.values()
    assert payload["failed_period"] == "Winter"
    assert payload["failed_year"] == 2026
    assert payload["target_period"] == "September"
    assert payload["target_year"] == 2027
    labels = [button.text() for button in dialog._retake_buttons]
    assert labels == ["September 2027", "Winter 2027"]
    assert "retake rule" in dialog.target_hint.text()
    dialog._retake_buttons[0].click()
    qapp.processEvents()
    chosen = dialog.values()
    assert chosen["target_period"] == "September"
    assert chosen["target_year"] == 2027
    dialog.close()


def test_overdue_record_retake_prefills_without_saving(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "overdue.db")
    course = db.add_course(
        "Process Control",
        "#C06E34",
        "Not passed yet",
        target_period="September",
        target_year=2026,
    )
    dialog = CourseDialog(
        title="Record retake",
        name=course.name,
        status=course.status,
        target_period=course.target_period,
        target_year=course.target_year,
        today=date(2026, 12, 24),
        record_overdue_retake=True,
    )
    payload = dialog.values()
    assert payload["status"] == "Retake"
    assert payload["failed_period"] == "September"
    assert payload["failed_year"] == 2026
    assert payload["target_period"] == "September"
    assert payload["target_year"] == 2027
    stored = db.get_course(course.id)
    assert stored is not None
    assert stored.status == "Not passed yet"
    dialog.close()
    db.close()


def test_new_course_semester_suggests_target(qapp) -> None:
    dialog = CourseDialog(today=date(2026, 12, 24))
    payload = dialog.values()
    assert payload["target_period"] == "Winter"
    assert payload["target_year"] == 2026
    assert "today's date" in dialog.target_hint.text()
    dialog.semester_combo.setCurrentIndex(dialog.semester_combo.findData(6))
    qapp.processEvents()
    payload = dialog.values()
    assert payload["target_period"] == "Spring"
    assert payload["target_year"] == 2027
    assert "semester 6" in dialog.target_hint.text()
    dialog.target_period_combo.setCurrentText("September")
    dialog.semester_combo.setCurrentIndex(dialog.semester_combo.findData(5))
    qapp.processEvents()
    kept = dialog.values()
    assert kept["target_period"] == "September"
    dialog.close()


def test_existing_inconsistent_retake_is_shown_not_rewritten(qapp) -> None:
    dialog = CourseDialog(
        title="Edit course",
        name="Organic Chemistry",
        status="Retake",
        target_period="Winter",
        target_year=2027,
        failed_period="Spring",
        failed_year=2026,
        today=date(2026, 12, 24),
    )
    payload = dialog.values()
    assert payload["target_period"] == "Winter"
    assert payload["target_year"] == 2027
    assert "usually September 2026 or Spring 2027" in dialog.issue_label.text()
    dialog.issue_action.click()
    qapp.processEvents()
    fixed = dialog.values()
    assert fixed["target_period"] == "Spring"
    assert fixed["target_year"] == 2027
    dialog.close()
