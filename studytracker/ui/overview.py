"""Οθόνη επισκόπησης με στατιστικά, θερμοχάρτη και ανάλυση ημέρας."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import EXAM_PERIOD_FILTERS
from studytracker.database import Database
from studytracker.stats import day_summaries, overview_stats
from studytracker.ui.day_breakdown import DayBreakdownPanel
from studytracker.ui.heatmap import ContributionHeatmap, HeatmapLegend
from studytracker.ui.weekly_chart import WeeklyBarChart
from studytracker.ui.widgets import StatCard, format_change, format_hours, muted_label, primary_button, section_title


class OverviewScreen(QWidget):
    addSessionRequested = Signal()
    addToDayRequested = Signal(str)
    editSessionRequested = Signal(int)
    deleteSessionRequested = Signal(int)
    filtersChanged = Signal()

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
        titles.addWidget(section_title("Επισκόπηση"))
        titles.addWidget(muted_label("Ημερολόγιο μελέτης, σταθμισμένη προσπάθεια και ημερήσια ανάλυση."))
        header.addLayout(titles, 1)
        self.add_button = primary_button("+ Καταχώριση Διαβάσματος")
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
        self._period_buttons["Όλες"].setChecked(True)
        filters.addSpacing(12)
        filters.addWidget(QLabel("Έτος"))
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1990, 2100)
        self.year_spin.setValue(date.today().year)
        self.year_spin.valueChanged.connect(self.refresh)
        filters.addWidget(self.year_spin)
        filters.addStretch()
        root.addLayout(filters)

        stats_row = QHBoxLayout()
        self.card_total = StatCard("Σύνολο ωρών")
        self.card_week = StatCard("Ώρες αυτή την εβδομάδα")
        self.card_month = StatCard("Ώρες αυτόν τον μήνα")
        self.card_days = StatCard("Ενεργές ημέρες διαβάσματος")
        for card in (self.card_total, self.card_week, self.card_month, self.card_days):
            stats_row.addWidget(card)
        root.addLayout(stats_row)

        chart_panel = QFrame()
        chart_panel.setObjectName("Panel")
        chart_layout = QVBoxLayout(chart_panel)
        chart_layout.setContentsMargins(12, 10, 12, 10)
        chart_layout.addWidget(muted_label("Εβδομαδιαία κατανομή ωρών"))
        self.chart = WeeklyBarChart()
        chart_layout.addWidget(self.chart)
        root.addWidget(chart_panel)

        splitter = QSplitter()
        heat_panel = QFrame()
        heat_panel.setObjectName("Panel")
        heat_layout = QVBoxLayout(heat_panel)
        heat_layout.setContentsMargins(12, 10, 12, 10)
        heat_header = QHBoxLayout()
        heat_header.addWidget(muted_label("Θερμοχάρτης συνεισφοράς"))
        heat_header.addStretch()
        self.legend = HeatmapLegend()
        heat_header.addWidget(self.legend)
        heat_layout.addLayout(heat_header)
        self.heatmap = ContributionHeatmap()
        self.heatmap.dayClicked.connect(self._on_day_clicked)
        heat_layout.addWidget(self.heatmap, 1)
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
        return "Όλες"

    def current_year(self) -> int:
        return int(self.year_spin.value())

    def set_filters(self, period: str | None = None, year: int | None = None) -> None:
        if period and period in self._period_buttons:
            self._period_buttons[period].setChecked(True)
        if year is not None:
            self.year_spin.setValue(int(year))
        self.refresh()

    def refresh(self) -> None:
        period = self.current_period()
        year = self.current_year()
        stats = overview_stats(self.db, exam_period=period, exam_year=year)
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
            exam_year=year,
            calendar_year=year,
        )
        self.heatmap.set_year(year)
        self.heatmap.set_summaries(self._summaries)
        if self._selected_date:
            self.heatmap.set_selected(self._selected_date)
            self.breakdown.show_day(self._selected_date, self._summaries.get(self._selected_date))
        self.filtersChanged.emit()

    def select_day(self, study_date: str) -> None:
        self._selected_date = study_date
        self.heatmap.set_selected(study_date)
        self.breakdown.show_day(study_date, self._summaries.get(study_date))

    def _on_day_clicked(self, study_date: str) -> None:
        self.select_day(study_date)
