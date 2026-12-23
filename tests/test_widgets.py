"""Offscreen PySide6 smoke tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from studytracker.database import Database
from studytracker.demo_data import seed_demo
from studytracker.ui.courses import CoursesScreen
from studytracker.ui.dialogs import SessionDialog
from studytracker.models import Course, format_course_standing
from studytracker.ui.heatmap import ContributionHeatmap, CourseHoursLegend, HeatmapLegend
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
    assert window.overview.next_rewards.isVisible()

    window.show_page("Courses")
    qapp.processEvents()
    assert window.courses.table.rowCount() >= 4
    assert window.courses.table.horizontalHeaderItem(2).text() == "Semester"

    window.show_page("Plan")
    qapp.processEvents()
    assert "passed" in window.plan.progress_label.text()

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


def test_course_legend_stays_compact_and_wraps(qapp) -> None:
    legend = CourseHoursLegend()
    rows = [
        (index, f"Course {index} Thermodynamics", "#3D7A5E", 10.0 + index)
        for index in range(1, 11)
    ]
    legend.set_courses(rows)
    legend.resize(920, 80)
    legend.show()
    qapp.processEvents()
    items = []
    layout = legend.layout()
    for index in range(layout.count()):
        widget = layout.itemAt(index).widget()
        if widget is not None:
            items.append(widget)
    assert len(items) == 10
    assert items[0].x() <= 2
    same_row = [item for item in items if abs(item.y() - items[0].y()) <= 2]
    assert len(same_row) >= 2
    for left, right in zip(same_row, same_row[1:]):
        gap = right.x() - (left.x() + left.width())
        assert 12 <= gap <= 22
    last_on_row = same_row[-1]
    assert last_on_row.x() + last_on_row.width() < legend.width() - 24
    wrapped = [item for item in items if item.y() > items[0].y() + 4]
    legend.resize(420, 120)
    qapp.processEvents()
    wrapped_narrow = [
        layout.itemAt(index).widget()
        for index in range(layout.count())
        if layout.itemAt(index).widget() is not None
        and layout.itemAt(index).widget().y() > items[0].y() + 4
    ]
    assert wrapped_narrow
    legend.close()


def test_course_standing_includes_hours_beside_target() -> None:
    course = Course(
        id=1,
        name="Thermodynamics",
        color_hex="#8F3D4C",
        status="Not passed yet",
        created_at="2026-01-01 00:00:00",
        target_period="Winter",
        target_year=2027,
    )
    assert (
        format_course_standing(course, lifetime_hours=12.5, target_period_hours=4.0)
        == "Target · Winter 2027 · 12.5 h studied · 4.0 h in sitting"
    )
    assert (
        format_course_standing(course, lifetime_hours=12.5, target_period_hours=12.5)
        == "Target · Winter 2027 · 12.5 h studied"
    )


def test_retake_standing_includes_target_and_hours() -> None:
    course = Course(
        id=2,
        name="Organic Chemistry",
        color_hex="#3B628F",
        status="Retake",
        created_at="2026-01-01 00:00:00",
        target_period="Winter",
        target_year=2027,
        failed_period="Spring",
        failed_year=2026,
    )
    assert (
        format_course_standing(course, lifetime_hours=12.5, target_period_hours=12.5)
        == "Retake · Spring 2026 · Target Winter 2027 · 12.5 h studied"
    )


def test_courses_retake_filter(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "retake-filter.db")
    db.add_course("Thermodynamics", "#8F3D4C", "Not passed yet", target_period="Winter", target_year=2027)
    db.add_course(
        "Organic Chemistry",
        "#3B628F",
        "Retake",
        target_period="Winter",
        target_year=2027,
        failed_period="Spring",
        failed_year=2026,
    )
    db.add_course("Physical Separations", "#724D82", "Passed", passed_period="Spring", passed_year=2026)
    listing = CoursesScreen(db)
    listing.refresh()
    listing.show()
    qapp.processEvents()
    assert listing.table.rowCount() == 3
    listing._pass_buttons["Retake"].setChecked(True)
    listing.refresh()
    qapp.processEvents()
    assert listing.table.rowCount() == 1
    assert listing.table.item(0, 1).text() == "Organic Chemistry"
    assert listing.table.item(0, 2).text() == "—"
    assert "Retake" in listing.table.item(0, 3).text()
    listing._pass_buttons["Not passed"].setChecked(True)
    listing.refresh()
    qapp.processEvents()
    assert listing.table.rowCount() == 1
    assert listing.table.item(0, 1).text() == "Thermodynamics"
    listing.close()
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
