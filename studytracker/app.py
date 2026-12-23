"""StudyTracker application startup."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from studytracker.database import Database
from studytracker.ui.main_window import MainWindow
from studytracker.ui.theme import apply_theme


def create_app(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance() or QApplication(argv or sys.argv)
    apply_theme(app)
    return app


def run(db_path: str | None = None) -> int:
    app = create_app()
    db = Database(db_path)
    window = MainWindow(db)
    window.show()
    code = app.exec()
    db.close()
    return int(code)
