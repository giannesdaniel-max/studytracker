#!/usr/bin/env python3
"""Offscreen screenshots for documentation and visual review."""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QScrollArea

from studytracker.database import Database
from studytracker.demo_data import seed_demo
from studytracker.rewards import evaluate_rewards
from studytracker.ui.dialogs import CourseDialog, SessionDialog
from studytracker.ui.main_window import MainWindow
from studytracker.ui.theme import apply_theme


def grab(widget, path: Path) -> None:
    widget.repaint()
    QApplication.processEvents()
    pixmap = widget.grab()
    path.parent.mkdir(parents=True, exist_ok=True)
    pixmap.save(str(path), "PNG")
    print(f"saved {path} ({pixmap.width()}x{pixmap.height()})")


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "screenshots")
    db_path = Path("/tmp/studytracker-demo.db")
    if db_path.exists():
        db_path.unlink()

    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    db = Database(db_path)
    seed_demo(db)
    evaluate_rewards(db, persist=True)

    window = MainWindow(db)
    window.resize(1440, 960)
    window.show()
    app.processEvents()

    window.overview.set_filters("All", 2026)
    multi_day = None
    fallback_day = None
    for study_date, summary in sorted(window.overview._summaries.items()):
        fallback_day = study_date
        if len(summary.courses) >= 2:
            multi_day = study_date
    window.overview.select_day(multi_day or fallback_day or "2026-10-06")
    app.processEvents()
    grab(window, out / "01-overview.png")

    window.show_page("Courses")
    app.processEvents()
    grab(window, out / "02-courses.png")

    window.resize(1440, 1280)
    window.show_page("Plan")
    window.plan.set_today(date(2026, 12, 24))
    window.plan.refresh()
    app.processEvents()
    grab(window, out / "02b-plan.png")
    window.resize(1440, 960)

    organic = db.get_course_by_name("Organic Chemistry")
    assert organic is not None
    window.open_course(organic.id)
    app.processEvents()
    grab(window, out / "03-course-page.png")

    materials = db.get_course_by_name("Materials Science")
    assert materials is not None
    dialog = SessionDialog(
        db,
        window,
        preset_course_id=materials.id,
        preset_date="2026-12-20",
        today=date(2026, 12, 24),
    )
    dialog.resize(560, 560)
    dialog.show()
    app.processEvents()
    grab(dialog, out / "04-add-session.png")
    dialog.close()

    used = [course.color_hex for course in db.list_courses()]
    course_dialog = CourseDialog(window, used_colors=used, today=date(2026, 12, 24))
    course_dialog.adjustSize()
    course_dialog.resize(max(course_dialog.sizeHint().width(), 540), course_dialog.sizeHint().height())
    course_dialog.show()
    app.processEvents()
    grab(course_dialog, out / "05-course-colours.png")
    course_dialog.close()

    retake_dialog = CourseDialog(
        window,
        title="Edit course",
        name="Heat Transfer",
        color="#A65B3E",
        status="Not passed yet",
        target_period="Winter",
        target_year=2026,
        today=date(2026, 12, 24),
    )
    retake_dialog.status_combo.setCurrentText("Retake")
    retake_dialog.adjustSize()
    retake_dialog.resize(max(retake_dialog.sizeHint().width(), 560), retake_dialog.sizeHint().height())
    retake_dialog.show()
    app.processEvents()
    grab(retake_dialog, out / "05b-retake-suggestions.png")
    retake_dialog.close()

    process = db.get_course_by_name("Process Control")
    assert process is not None
    overdue_dialog = CourseDialog(
        window,
        title="Record retake",
        name=process.name,
        color=process.color_hex,
        status=process.status,
        target_period=process.target_period,
        target_year=process.target_year,
        semester=process.semester,
        today=date(2026, 12, 24),
        record_overdue_retake=True,
    )
    overdue_dialog.adjustSize()
    overdue_dialog.resize(max(overdue_dialog.sizeHint().width(), 560), overdue_dialog.sizeHint().height())
    overdue_dialog.show()
    app.processEvents()
    grab(overdue_dialog, out / "05c-overdue-retake.png")
    overdue_dialog.close()

    edit_dialog = CourseDialog(
        window,
        title="Edit course",
        name=organic.name,
        color=organic.color_hex,
        status=organic.status,
        passed_period=organic.passed_period,
        passed_year=organic.passed_year,
        passed_date=organic.passed_date,
        target_period=organic.target_period,
        target_year=organic.target_year,
        failed_period=organic.failed_period,
        failed_year=organic.failed_year,
        semester=organic.semester,
        today=date(2026, 12, 24),
    )
    edit_dialog.adjustSize()
    edit_dialog.resize(max(edit_dialog.sizeHint().width(), 560), edit_dialog.sizeHint().height())
    edit_dialog.show()
    app.processEvents()
    grab(edit_dialog, out / "06-edit-course.png")
    edit_dialog.close()

    window.show_page("Rewards")
    app.processEvents()
    rewards_scroll = window.rewards.findChild(QScrollArea)
    if rewards_scroll is not None:
        rewards_scroll.verticalScrollBar().setValue(rewards_scroll.verticalScrollBar().maximum() // 2)
        app.processEvents()
    grab(window, out / "07-rewards.png")

    window.close()
    db.close()


if __name__ == "__main__":
    main()
