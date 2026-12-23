"""Overview screen with statistics, heatmap, and day breakdown."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import EXAM_PERIOD_FILTERS, FILTER_ALL, FILTER_ALL_YEARS, is_all_periods
from studytracker.database import Database
from studytracker.stats import day_summaries, overview_stats
from studytracker.ui.day_breakdown import DayBreakdownPanel
from studytracker.rewards import evaluate_rewards
from studytracker.ui.heatmap import ContributionHeatmap, CourseHoursLegend, HeatmapLegend
from studytracker.ui.rewards_view import NextRewardsPanel
from studytracker.ui.weekly_chart import WeeklyBarChart
from studytracker.ui.widgets import StatCard, format_change, format_hours, muted_label, primary_button, section_title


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

        root = QVBoxLayout(self)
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

        filters = QHBoxLayout()
        self.period_group = QButtonGroup(self)
        self.period_group.setExclusive(True)
        self._period_buttons: dict[str, QPushButton] = {}
        for label in EXAM_PERIOD_FILTERS:
            button = QPushButton(label)
            button.setObjectName("FilterButton")
            button.setCheckable(True)
            self.period_group.addButton(button)
            button.clicked.connect(self.refresh)
            filters.addWidget(button)
            self._period_buttons[label] = button
        self._period_buttons[FILTER_ALL].setChecked(True)
        filters.addSpacing(12)
        filters.addWidget(QLabel("Year"))
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1990, 2100)
        self.year_spin.setValue(date.today().year)
        self.year_spin.valueChanged.connect(self._year_changed)
        filters.addWidget(self.year_spin)
        self.all_years_button = QPushButton(FILTER_ALL_YEARS)
        self.all_years_button.setObjectName("FilterButton")
        self.all_years_button.setCheckable(True)
        self.all_years_button.clicked.connect(self.refresh)
        filters.addWidget(self.all_years_button)
        filters.addStretch()
        root.addLayout(filters)

        stats_row = QHBoxLayout()
        self.card_total = StatCard("Total hours")
        self.card_week = StatCard("Hours this week")
        self.card_month = StatCard("Hours this month")
        self.card_days = StatCard("Active study days")
        for card in (self.card_total, self.card_week, self.card_month, self.card_days):
            stats_row.addWidget(card)
        root.addLayout(stats_row)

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

        splitter = QSplitter()
        splitter.setMinimumHeight(320)
        heat_panel = QFrame()
        heat_panel.setObjectName("Panel")
        heat_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        heat_layout = QVBoxLayout(heat_panel)
        heat_layout.setContentsMargins(12, 10, 12, 10)
        heat_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        heat_header = QHBoxLayout()
        heat_header.addWidget(muted_label("Contribution heatmap"))
        heat_header.addStretch()
        self.legend = HeatmapLegend()
        heat_header.addWidget(self.legend)
        heat_layout.addLayout(heat_header)
        self.heatmap = ContributionHeatmap()
        self.heatmap.dayClicked.connect(self._on_day_clicked)
        heat_layout.addWidget(self.heatmap)
        self.course_legend = CourseHoursLegend()
        self.course_legend.courseClicked.connect(self.courseOpened.emit)
        heat_layout.addWidget(self.course_legend)
        heat_layout.addStretch()
        splitter.addWidget(heat_panel)

        self.breakdown = DayBreakdownPanel()
        self.breakdown.addRequested.connect(self.addToDayRequested.emit)
        self.breakdown.editRequested.connect(self.editSessionRequested.emit)
        self.breakdown.deleteRequested.connect(self.deleteSessionRequested.emit)
        splitter.addWidget(self.breakdown)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([860, 420])
        root.addWidget(splitter, 1)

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

        self._summaries = day_summaries(
            self.db,
            exam_period=period,
            exam_year=exam_year,
            calendar_year=year,
        )
        self.heatmap.set_year(year)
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

    def select_day(self, study_date: str) -> None:
        self._selected_date = study_date
        self.heatmap.set_selected(study_date)
        self.breakdown.show_day(study_date, self._summaries.get(study_date))

    def _on_day_clicked(self, study_date: str) -> None:
        self.select_day(study_date)
