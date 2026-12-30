"""StudyTracker application startup."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from studytracker.database import Database
from studytracker.icons import load_app_icon, set_windows_app_id
from studytracker.ui.main_window import MainWindow
from studytracker.ui.theme import apply_theme


def create_app(argv: list[str] | None = None) -> QApplication:
    set_windows_app_id()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication.instance() or QApplication(argv or sys.argv)
    apply_theme(app)
    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    return app


def run(db_path: str | None = None) -> int:
    set_windows_app_id()
    app = create_app()
    db = Database(db_path)
    window = MainWindow(db)
    icon = load_app_icon()
    if not icon.isNull():
        window.setWindowIcon(icon)
    window.show()
    code = app.exec()
    db.close()
    return int(code)
