"""Overview screen with statistics, heatmap, and day breakdown."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import EXAM_PERIOD_FILTERS, FILTER_ALL, FILTER_ALL_YEARS, is_all_periods
from studytracker.database import Database
from studytracker.sittings import heatmap_span_for_view, period_for_date
from studytracker.stats import day_summaries, overview_stats
from studytracker.ui.day_breakdown import DayBreakdownPanel
from studytracker.rewards import evaluate_rewards
from studytracker.ui.heatmap import ContributionHeatmap, CourseHoursLegend, HeatmapLegend
from studytracker.ui.rewards_view import NextRewardsPanel
from studytracker.ui.weekly_chart import WeeklyBarChart
from studytracker.ui.widgets import StatCard, format_change, format_hours, muted_label, primary_button, section_title

NARROW_OVERVIEW = 820


class OverviewScreen(QWidget):
    addSessionRequested = Signal()
    addToDayRequested = Signal(str)
    editSessionRequested = Signal(int)
    deleteSessionRequested = Signal(int)
    filtersChanged = Signal()
    courseOpened = Signal(int)
    rewardsRequested = Signal()

    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._selected_date: str | None = None
        self._summaries = {}
        current_period, current_year = period_for_date(date.today())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(section_title("Overview"))
        header.addLayout(titles, 1)
        self.add_button = primary_button("+ Log Study")
        self.add_button.clicked.connect(self.addSessionRequested.emit)
        header.addWidget(self.add_button)
        root.addLayout(header)

        filters_host = QWidget()
        filters = QGridLayout(filters_host)
        filters.setContentsMargins(0, 0, 0, 0)
        filters.setHorizontalSpacing(6)
        filters.setVerticalSpacing(6)
        self.period_group = QButtonGroup(self)
        self.period_group.setExclusive(True)
        self._period_buttons: dict[str, QPushButton] = {}
        for index, label in enumerate(EXAM_PERIOD_FILTERS):
            button = QPushButton(label)
            button.setObjectName("FilterButton")
            button.setCheckable(True)
            self.period_group.addButton(button)
            button.clicked.connect(self.refresh)
            filters.addWidget(button, 0, index)
            self._period_buttons[label] = button
        self._period_buttons[FILTER_ALL].setChecked(True)
        filters.addWidget(QLabel("Year"), 1, 0)
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1990, 2100)
        self.year_spin.setValue(current_year)
        self.year_spin.valueChanged.connect(self._year_changed)
        filters.addWidget(self.year_spin, 1, 1)
        self.all_years_button = QPushButton(FILTER_ALL_YEARS)
        self.all_years_button.setObjectName("FilterButton")
        self.all_years_button.setCheckable(True)
        self.all_years_button.clicked.connect(self.refresh)
        filters.addWidget(self.all_years_button, 1, 2)
        root.addWidget(filters_host)
        self._current_period_default = current_period

        self.stats_host = QWidget()
        self.stats_grid = QGridLayout(self.stats_host)
        self.stats_grid.setContentsMargins(0, 0, 0, 0)
        self.stats_grid.setSpacing(8)
        self.card_total = StatCard("Total hours")
        self.card_week = StatCard("Hours this week")
        self.card_month = StatCard("Hours this month")
        self.card_days = StatCard("Active study days")
        self._stat_cards = (self.card_total, self.card_week, self.card_month, self.card_days)
        root.addWidget(self.stats_host)

        chart_panel = QFrame()
        chart_panel.setObjectName("Panel")
        chart_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        chart_panel.setFixedHeight(168)
        chart_layout = QVBoxLayout(chart_panel)
        chart_layout.setContentsMargins(12, 6, 12, 6)
        chart_layout.setSpacing(2)
        chart_layout.addWidget(muted_label("Weekly hours"))
        self.chart = WeeklyBarChart()
        self.chart.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        chart_layout.addWidget(self.chart)
        root.addWidget(chart_panel)

        self.next_rewards = NextRewardsPanel()
        self.next_rewards.clicked.connect(self.rewardsRequested.emit)
        root.addWidget(self.next_rewards)

        self.splitter = QSplitter()
        self.splitter.setMinimumHeight(280)
        heat_panel = QFrame()
        heat_panel.setObjectName("Panel")
        heat_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        heat_layout = QVBoxLayout(heat_panel)
        heat_layout.setContentsMargins(12, 10, 12, 10)
        heat_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        heat_header = QHBoxLayout()
        heat_title = muted_label("Contribution heatmap")
        heat_title.setWordWrap(True)
        heat_header.addWidget(heat_title)
        heat_header.addStretch()
        heat_layout.addLayout(heat_header)
        self.legend = HeatmapLegend()
        heat_layout.addWidget(self.legend)
        self.heatmap = ContributionHeatmap()
        self.heatmap.dayClicked.connect(self._on_day_clicked)
        heat_scroll = QScrollArea()
        heat_scroll.setWidgetResizable(False)
        heat_scroll.setFrameShape(QFrame.Shape.NoFrame)
        heat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        heat_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        heat_scroll.setWidget(self.heatmap)
        heat_scroll.setMinimumHeight(150)
        heat_layout.addWidget(heat_scroll)
        self.course_legend = CourseHoursLegend()
        self.course_legend.courseClicked.connect(self.courseOpened.emit)
        heat_layout.addWidget(self.course_legend)
        heat_layout.addStretch()
        self.splitter.addWidget(heat_panel)

        self.breakdown = DayBreakdownPanel()
        self.breakdown.addRequested.connect(self.addToDayRequested.emit)
        self.breakdown.editRequested.connect(self.editSessionRequested.emit)
        self.breakdown.deleteRequested.connect(self.deleteSessionRequested.emit)
        self.splitter.addWidget(self.breakdown)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.setSizes([860, 420])
        root.addWidget(self.splitter, 1)

        scroll.setWidget(body)
        outer.addWidget(scroll)
        self._layout_stats(wide=True)
        self._layout_splitter(wide=True)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        wide = self.width() >= NARROW_OVERVIEW
        self._layout_stats(wide=wide)
        self._layout_splitter(wide=wide)

    def _layout_stats(self, *, wide: bool) -> None:
        for card in self._stat_cards:
            self.stats_grid.removeWidget(card)
        if wide:
            for index, card in enumerate(self._stat_cards):
                self.stats_grid.addWidget(card, 0, index)
        else:
            for index, card in enumerate(self._stat_cards):
                self.stats_grid.addWidget(card, index // 2, index % 2)

    def _layout_splitter(self, *, wide: bool) -> None:
        orientation = Qt.Orientation.Horizontal if wide else Qt.Orientation.Vertical
        if self.splitter.orientation() != orientation:
            self.splitter.setOrientation(orientation)
            if wide:
                self.splitter.setSizes([860, 420])
            else:
                self.splitter.setSizes([420, 280])

    def current_period(self) -> str:
        for label, button in self._period_buttons.items():
            if button.isChecked():
                return label
        return FILTER_ALL

    def current_year(self) -> int:
        return int(self.year_spin.value())

    def current_exam_year(self) -> int | None:
        if self.all_years_button.isChecked():
            return None
        return self.current_year()

    def set_filters(self, period: str | None = None, year: int | None = None) -> None:
        if period and period in self._period_buttons:
            self._period_buttons[period].setChecked(True)
        if year is not None:
            self.all_years_button.setChecked(False)
            self.year_spin.setValue(int(year))
        self.refresh()

    def _year_changed(self) -> None:
        self.all_years_button.setChecked(False)
        self.refresh()

    def refresh(self) -> None:
        period = self.current_period()
        year = self.current_year()
        exam_year = self.current_exam_year()
        stats = overview_stats(self.db, exam_period=period, exam_year=exam_year)
        self.card_total.set_value(format_hours(stats["total_hours"]))
        self.card_week.set_value(
            format_hours(stats["hours_this_week"]),
            format_change(stats["week_change_pct"]),
        )
        self.card_month.set_value(
            format_hours(stats["hours_this_month"]),
            format_change(stats["month_change_pct"]),
        )
        self.card_days.set_value(str(stats["active_study_days"]))
        self.chart.set_bars(stats["weekly_bars"])

        calendar_year = year if exam_year is None else None
        self._summaries = day_summaries(
            self.db,
            exam_period=period,
            exam_year=exam_year,
            calendar_year=calendar_year,
        )
        span_period = None if is_all_periods(period) else period
        start, end = heatmap_span_for_view(span_period or FILTER_ALL, year)
        if exam_year is None:
            start, end = date(year, 1, 1), date(year, 12, 31)
        self.heatmap.set_range(start, end)
        self.heatmap.resize(self.heatmap.sizeHint())
        self.heatmap.set_summaries(self._summaries)
        self._refresh_course_legend(period, exam_year)
        states, _ = evaluate_rewards(self.db, persist=True)
        self.next_rewards.set_states(states)
        if self._selected_date:
            self.heatmap.set_selected(self._selected_date)
            self.breakdown.show_day(self._selected_date, self._summaries.get(self._selected_date))
        self.filtersChanged.emit()

    def _refresh_course_legend(self, period: str, exam_year: int | None) -> None:
        rows: list[tuple[int, str, str, float]] = []
        exam_period = None if is_all_periods(period) else period
        for course in self.db.list_courses():
            hours = self.db.course_hours(course.id, exam_period=exam_period, exam_year=exam_year)
            if hours <= 0:
                continue
            rows.append((course.id, course.name, course.color_hex, hours))
        self.course_legend.set_courses(rows)
        self.course_legend.relayout()
        self.course_legend.updateGeometry()

    def select_day(self, study_date: str) -> None:
        self._selected_date = study_date
        self.heatmap.set_selected(study_date)
        self.breakdown.show_day(study_date, self._summaries.get(study_date))

    def _on_day_clicked(self, study_date: str) -> None:
        self.select_day(study_date)
