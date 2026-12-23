"""Offscreen PySide6 smoke tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from studytracker.database import Database
from studytracker.demo_data import seed_demo
from studytracker.ui.dialogs import SessionDialog
from studytracker.ui.heatmap import ContributionHeatmap, HeatmapLegend
from studytracker.ui.main_window import MainWindow
from studytracker.ui.theme import apply_theme
from studytracker.ui.weekly_chart import WeeklyBarChart


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


def test_heatmap_and_chart_paint(qapp) -> None:
    heatmap = ContributionHeatmap()
    heatmap.resize(900, 180)
    heatmap.set_year(2026)
    heatmap.show()
    qapp.processEvents()
    pixmap = heatmap.grab()
    assert not pixmap.isNull()
    assert pixmap.width() > 0

    legend = HeatmapLegend(base_color="#8F3D4C")
    legend.show()
    qapp.processEvents()
    assert not legend.grab().isNull()

    chart = WeeklyBarChart()
    chart.resize(400, 160)
    chart.set_bars(
        [{"date": f"2026-12-2{i}", "weekday": i, "hours": float(i)} for i in range(7)]
    )
    chart.show()
    qapp.processEvents()
    assert not chart.grab().isNull()


def test_main_window_smoke(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "ui.db")
    seed_demo(db)
    window = MainWindow(db)
    window.resize(1380, 900)
    window.show()
    qapp.processEvents()
    window.overview.set_filters("All", 2026)
    window.overview.select_day("2026-10-06")
    qapp.processEvents()
    assert window.overview.heatmap.year() == 2026
    assert "Transport" in window.overview.breakdown.meta.text() or window.overview.breakdown.title.text()
    assert window.overview.course_legend.layout().count() >= 2

    window.show_page("Courses")
    qapp.processEvents()
    assert window.courses.table.rowCount() >= 4

    organic = db.get_course_by_name("Organic Chemistry")
    assert organic is not None
    window.open_course(organic.id)
    qapp.processEvents()
    assert window.course_detail.history.rowCount() >= 2
    assert window.course_detail.sessions.item(0, 0).text().count("/") == 2

    window.show_page("Rewards")
    qapp.processEvents()
    window.show_page("Data")
    qapp.processEvents()
    assert "ui.db" in window.data.path_label.text()

    dialog = SessionDialog(db, window, preset_course_id=organic.id, preset_date="2026-12-20")
    dialog.show()
    qapp.processEvents()
    payload = dialog.payload()
    assert payload["course_id"] == organic.id
    assert payload["study_date"] == "2026-12-20"
    assert "Duration:" in dialog.duration_label.text()
    dialog.close()
    window.close()
    db.close()


def test_ui_has_no_emoji(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "clean.db")
    window = MainWindow(db)
    texts = []
    for widget in window.findChildren(type(window.banner)):
        texts.append(widget.text())
    joined = " ".join(texts)
    for char in joined:
        assert ord(char) < 0x1F300
    window.close()
    db.close()
