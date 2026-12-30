"""Selected-day breakdown panel."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import DIFFICULTY_LABELS
from studytracker.models import DaySummary
from studytracker.timeutil import format_decimal, format_long_date
from studytracker.ui.widgets import (
    ColorSwatch,
    format_hours,
    ghost_button,
    ghost_danger_button,
    muted_label,
    primary_button,
    section_title,
)


class DayBreakdownPanel(QFrame):
    addRequested = Signal(str)
    editRequested = Signal(int)
    deleteRequested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumHeight(180)
        self.setMinimumWidth(200)
        self._date: str | None = None
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        self.title = section_title("Day")
        self.meta = muted_label("Select a day on the heatmap.")
        self.meta.setWordWrap(True)
        self.add_button = primary_button("+ Add to Day")
        self.add_button.clicked.connect(self._emit_add)
        self.add_button.setEnabled(False)

        root.addWidget(self.title)
        root.addWidget(self.meta)
        root.addWidget(self.add_button)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.sessions_host = QWidget()
        self.sessions_layout = QVBoxLayout(self.sessions_host)
        self.sessions_layout.setContentsMargins(0, 0, 0, 0)
        self.sessions_layout.setSpacing(8)
        self.sessions_layout.addStretch()
        self.scroll.setWidget(self.sessions_host)
        root.addWidget(self.scroll, 1)

    def _emit_add(self) -> None:
        if self._date:
            self.addRequested.emit(self._date)

    def clear(self) -> None:
        self._date = None
        self.title.setText("Day")
        self.meta.setText("Select a day on the heatmap.")
        self.add_button.setEnabled(False)
        self._clear_sessions()

    def show_day(self, study_date: str, summary: DaySummary | None) -> None:
        self._date = study_date
        self.add_button.setEnabled(True)
        self.title.setText(format_long_date(study_date))
        self._clear_sessions()
        if summary is None:
            self.meta.setText("No study logged for this day.")
            empty = muted_label("You may add a backfilled session.")
            self.sessions_layout.insertWidget(0, empty)
            return

        day_no = (
            f"Study Day #{summary.study_day_number}"
            if summary.study_day_number
            else "Study Day"
        )
        self.meta.setText(
            f"{day_no}  ·  {format_hours(summary.hours)}  ·  "
            f"weighted effort {format_decimal(summary.effort, 2)}"
        )
        for session in summary.sessions:
            self.sessions_layout.insertWidget(
                self.sessions_layout.count() - 1, self._session_card(session)
            )

    def _clear_sessions(self) -> None:
        while self.sessions_layout.count() > 1:
            item = self.sessions_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _session_card(self, session) -> QWidget:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(3)

        header = QHBoxLayout()
        header.addWidget(ColorSwatch(session.color_hex, 12))
        name = QLabel(session.course_name)
        name.setObjectName("CourseName")
        header.addWidget(name, 1)
        hours = QLabel(format_hours(session.duration_hours))
        header.addWidget(hours)
        layout.addLayout(header)

        detail = muted_label(
            f"{session.start_time}–{session.end_time}  ·  "
            f"{DIFFICULTY_LABELS.get(session.difficulty, '')}  ·  "
            f"{session.exam_period} {session.exam_year}"
        )
        layout.addWidget(detail)
        if session.notes:
            notes = QLabel(session.notes)
            notes.setWordWrap(True)
            layout.addWidget(notes)

        actions = QHBoxLayout()
        actions.addStretch()
        edit = ghost_button("Edit")
        delete = ghost_danger_button("Delete")
        edit.clicked.connect(lambda _=False, sid=session.id: self.editRequested.emit(sid))
        delete.clicked.connect(lambda _=False, sid=session.id: self.deleteRequested.emit(sid))
        actions.addWidget(edit)
        actions.addWidget(delete)
        layout.addLayout(actions)
        return card
