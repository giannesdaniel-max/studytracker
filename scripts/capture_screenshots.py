#!/usr/bin/env python3
"""Offscreen screenshots for documentation and visual review."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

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
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/opt/cursor/artifacts")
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

    organic = db.get_course_by_name("Organic Chemistry")
    assert organic is not None
    window.open_course(organic.id)
    app.processEvents()
    grab(window, out / "02-course-repo.png")

    dialog = SessionDialog(
        db,
        window,
        preset_course_id=organic.id,
        preset_date="2026-12-20",
        preset_period="Winter",
        preset_year=2026,
    )
    dialog.resize(560, 500)
    dialog.show()
    app.processEvents()
    grab(dialog, out / "03-add-session.png")
    dialog.close()

    used = [course.color_hex for course in db.list_courses()]
    course_dialog = CourseDialog(window, used_colors=used)
    course_dialog.resize(500, 460)
    course_dialog.show()
    app.processEvents()
    grab(course_dialog, out / "05-course-colours.png")
    course_dialog.close()

    window.show_page("Rewards")
    app.processEvents()
    grab(window, out / "04-rewards.png")

    window.close()
    db.close()


if __name__ == "__main__":
    main()
