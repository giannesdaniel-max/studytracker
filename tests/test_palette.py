"""Course palette, custom hex colours, and PowerShell installer encoding."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from studytracker.constants import (
    COURSE_PALETTE,
    PALETTE_HEX,
    next_palette_color,
    normalize_hex_color,
)
from studytracker.database import Database, DatabaseError
from studytracker.ui.courses import CourseDetailScreen, CoursesScreen
from studytracker.ui.dialogs import CourseDialog
from studytracker.ui.theme import apply_theme

ROOT = Path(__file__).resolve().parents[1]
HEX_RE = re.compile(r"^#[0-9A-F]{6}$")
INSTALLER = ROOT / "scripts" / "install_shortcut.ps1"


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


def test_course_palette_has_24_unique_hex_colours() -> None:
    assert len(COURSE_PALETTE) == 24
    names = [name for name, _ in COURSE_PALETTE]
    colors = [color for _, color in COURSE_PALETTE]
    assert len(set(names)) == 24
    assert len(set(colors)) == 24
    assert PALETTE_HEX == tuple(colors)
    for name, color in COURSE_PALETTE:
        assert name.strip()
        assert HEX_RE.fullmatch(color), color
        assert normalize_hex_color(color.lower()) == color


def test_normalize_hex_color_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        normalize_hex_color("#abc")
    with pytest.raises(ValueError):
        normalize_hex_color("3D7A5E")
    with pytest.raises(ValueError):
        normalize_hex_color("#GGHHII")
    assert normalize_hex_color(" #3d7a5e ") == "#3D7A5E"


def test_next_palette_color_picks_first_unused_then_cycles() -> None:
    assert next_palette_color([]) == PALETTE_HEX[0]
    assert next_palette_color([PALETTE_HEX[0]]) == PALETTE_HEX[1]
    used = list(PALETTE_HEX[:3])
    assert next_palette_color(used) == PALETTE_HEX[3]
    # A gap is filled before later unused colours.
    assert next_palette_color([PALETTE_HEX[0], PALETTE_HEX[2]]) == PALETTE_HEX[1]
    # Custom colours do not consume palette slots.
    assert next_palette_color(["#112233"]) == PALETTE_HEX[0]
    assert next_palette_color(list(PALETTE_HEX)) == PALETTE_HEX[0]
    cycled = list(PALETTE_HEX) + [PALETTE_HEX[0]]
    assert next_palette_color(cycled) == PALETTE_HEX[1]


def test_add_course_assigns_first_unused_palette_colour(db: Database) -> None:
    first = db.add_course("Transport Phenomena II")
    second = db.add_course("Thermodynamics")
    assert first.color_hex == PALETTE_HEX[0]
    assert second.color_hex == PALETTE_HEX[1]
    db.delete_course(first.id)
    replacement = db.add_course("Fluid Mechanics")
    assert replacement.color_hex == PALETTE_HEX[0]


def test_custom_hex_colour_saves_and_updates(db: Database) -> None:
    course = db.add_course("Process Control", "#1a2b3c")
    assert course.color_hex == "#1A2B3C"
    updated = db.update_course(course.id, color_hex="#c0ffee", name="Process Dynamics")
    assert updated.color_hex == "#C0FFEE"
    assert updated.name == "Process Dynamics"
    stored = db.get_course(course.id)
    assert stored is not None
    assert stored.color_hex == "#C0FFEE"


def test_invalid_course_colour_is_rejected(db: Database) -> None:
    with pytest.raises(DatabaseError):
        db.add_course("Bad Colour", "#123")
    course = db.add_course("Good Colour", "#3D7A5E")
    with pytest.raises(DatabaseError):
        db.update_course(course.id, color_hex="navy")


def test_course_dialog_shows_palette_custom_preview_and_unused_default(qapp) -> None:
    dialog = CourseDialog(used_colors=[PALETTE_HEX[0], PALETTE_HEX[1]])
    dialog.show()
    qapp.processEvents()
    assert len(dialog._color_buttons) == 24
    assert dialog.custom_button.text() == "Custom…"
    payload = dialog.values()
    name, color, status = payload["name"], payload["color"], payload["status"]
    assert color == PALETTE_HEX[2]
    assert dialog.preview_hex.text() == PALETTE_HEX[2]
    assert dialog.preview_swatch.color() == PALETTE_HEX[2]
    dialog._apply_color("#1a2b3c")
    assert dialog.values()["color"] == "#1A2B3C"
    assert dialog.preview_hex.text() == "#1A2B3C"
    assert dialog.preview_swatch.color() == "#1A2B3C"
    assert all(not button.isChecked() for button in dialog._color_buttons)
    dialog.close()


def test_edit_course_dialog_prefills_name_and_custom_colour(qapp) -> None:
    dialog = CourseDialog(
        title="Edit course",
        name="Organic Chemistry",
        color="#C0FFEE",
        status="Retake",
        target_period="Winter",
        target_year=2027,
        failed_period="Spring",
        failed_year=2026,
    )
    assert dialog.windowTitle() == "Edit course"
    payload = dialog.values()
    assert payload["name"] == "Organic Chemistry"
    assert payload["color"] == "#C0FFEE"
    assert payload["status"] == "Retake"
    assert payload["target_period"] == "Winter"
    assert payload["target_year"] == 2027
    assert payload["failed_period"] == "Spring"
    assert payload["failed_year"] == 2026
    assert payload["semester"] is None
    dialog.semester_combo.setCurrentIndex(dialog.semester_combo.findData(3))
    assert dialog.values()["semester"] == 3
    dialog.close()


def test_course_repo_edit_refreshes_detail_and_overview(qapp, tmp_path: Path, monkeypatch) -> None:
    db = Database(tmp_path / "edit-course.db")
    course = db.add_course("Organic Chemistry", "#3B628F", "Retake")
    db.add_session(course.id, "Winter", 2026, "2026-10-08", "10:00", "13:00", 4, "SN1")

    detail = CourseDetailScreen(db)
    detail.show_course(course.id, 2026)
    detail.show()
    qapp.processEvents()
    assert detail.edit_course_btn.text() == "Edit course"
    assert detail.swatch.color() == "#3B628F"
    assert detail.legend._base_color == "#3B628F"

    def fake_exec(self) -> int:
        self.name_edit.setText("Organic Chemistry II")
        self._apply_color("#C0FFEE")
        return CourseDialog.DialogCode.Accepted

    monkeypatch.setattr(CourseDialog, "exec", fake_exec)
    detail._edit_course()
    qapp.processEvents()
    updated = db.get_course(course.id)
    assert updated is not None
    assert updated.name == "Organic Chemistry II"
    assert updated.color_hex == "#C0FFEE"
    assert detail.title.text() == "Organic Chemistry II"
    assert detail.swatch.color() == "#C0FFEE"
    assert detail.legend._base_color == "#C0FFEE"

    listing = CoursesScreen(db)
    listing.refresh()
    listing.show()
    qapp.processEvents()
    listing._edit_course(course.id)
    qapp.processEvents()
    assert listing.table.item(0, 1).text() == "Organic Chemistry II"
    detail.close()
    listing.close()
    db.close()


def test_courses_list_delete_removes_course_and_sessions(qapp, tmp_path: Path, monkeypatch) -> None:
    db = Database(tmp_path / "delete-course.db")
    keep = db.add_course("Thermodynamics", "#8F3D4C")
    gone = db.add_course("Organic Chemistry", "#3B628F")
    db.add_session(keep.id, "Winter", 2026, "2026-10-06", "09:00", "11:00", 2, "Rankine")
    db.add_session(gone.id, "Winter", 2026, "2026-10-08", "10:00", "13:00", 4, "SN1")

    listing = CoursesScreen(db)
    listing.refresh()
    listing.show()
    qapp.processEvents()
    assert listing.table.rowCount() == 2
    actions = listing.table.cellWidget(0, 6)
    labels = [button.text() for button in actions.findChildren(QPushButton)]
    assert labels == ["Open", "Edit", "Delete"]

    asked: list[str] = []

    def fake_question(parent, title, text, *args, **kwargs):
        asked.append(text)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", fake_question)
    listing._delete_course(gone.id)
    qapp.processEvents()
    assert asked == ["Delete the course “Organic Chemistry” and all of its sessions?"]
    assert db.get_course(gone.id) is None
    assert db.list_sessions(course_id=gone.id) == []
    assert db.get_course(keep.id) is not None
    assert len(db.list_sessions(course_id=keep.id)) == 1
    assert listing.table.rowCount() == 1
    assert listing.table.item(0, 1).text() == "Thermodynamics"
    listing.close()
    db.close()


def test_install_shortcut_script_is_pure_ascii() -> None:
    raw = INSTALLER.read_bytes()
    assert raw, "installer script is empty"
    assert all(byte < 128 for byte in raw)
    text = raw.decode("ascii")
    assert "—" not in text
    assert "→" not in text
    assert "StudyTracker - Academic study ledger" in text
    assert "right-click -> Pin to taskbar" in text
