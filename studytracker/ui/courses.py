"""Προβολή μαθημάτων και σελίδα ιστορικού μαθήματος."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import COURSE_STATUSES, DIFFICULTY_LABELS
from studytracker.database import Database, DatabaseError
from studytracker.stats import day_summaries
from studytracker.ui.dialogs import CourseDialog
from studytracker.ui.heatmap import ContributionHeatmap, HeatmapLegend
from studytracker.ui.widgets import (
    ColorSwatch,
    danger_button,
    format_hours,
    muted_label,
    primary_button,
    secondary_button,
    section_title,
)


class CoursesScreen(QWidget):
    courseOpened = Signal(int)
    coursesChanged = Signal()

    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._period = "Όλες"
        self._year = 2026

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(section_title("Μαθήματα"))
        titles.addWidget(muted_label("Κάθε μάθημα διατηρεί πλήρες ιστορικό ανά εξεταστική περίοδο."))
        header.addLayout(titles, 1)
        add = primary_button("+ Νέο μάθημα")
        add.clicked.connect(self._add_course)
        header.addWidget(add)
        root.addLayout(header)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["", "Μάθημα", "Κατάσταση", "Ώρες εξεταστικής", "Ώρες συνόλου", ""]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(self._open_row)
        root.addWidget(self.table, 1)

        hint = muted_label("Διπλό κλικ σε μάθημα για άνοιγμα της σελίδας ιστορικού.")
        root.addWidget(hint)

    def set_context(self, period: str, year: int) -> None:
        self._period = period
        self._year = year
        self.refresh()

    def refresh(self) -> None:
        courses = self.db.list_courses()
        self.table.setRowCount(len(courses))
        for row, course in enumerate(courses):
            swatch_host = QWidget()
            swatch_layout = QHBoxLayout(swatch_host)
            swatch_layout.setContentsMargins(8, 4, 8, 4)
            swatch_layout.addWidget(ColorSwatch(course.color_hex, 16))
            swatch_layout.addStretch()
            self.table.setCellWidget(row, 0, swatch_host)

            name_item = QTableWidgetItem(course.name)
            name_item.setData(Qt.ItemDataRole.UserRole, course.id)
            self.table.setItem(row, 1, name_item)
            self.table.setItem(row, 2, QTableWidgetItem(course.status))

            period_hours = self.db.course_hours(
                course.id,
                exam_period=None if self._period == "Όλες" else self._period,
                exam_year=self._year,
            )
            lifetime = self.db.course_hours(course.id)
            self.table.setItem(row, 3, QTableWidgetItem(format_hours(period_hours)))
            self.table.setItem(row, 4, QTableWidgetItem(format_hours(lifetime)))

            open_btn = secondary_button("Άνοιγμα")
            open_btn.clicked.connect(lambda _=False, cid=course.id: self.courseOpened.emit(cid))
            self.table.setCellWidget(row, 5, open_btn)
            self.table.setRowHeight(row, 40)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

    def _open_row(self, row: int, _column: int) -> None:
        item = self.table.item(row, 1)
        if item:
            self.courseOpened.emit(int(item.data(Qt.ItemDataRole.UserRole)))

    def _add_course(self) -> None:
        dialog = CourseDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name, color, status = dialog.values()
        try:
            self.db.add_course(name, color, status)
        except DatabaseError as exc:
            QMessageBox.warning(self, "Μάθημα", str(exc))
            return
        self.refresh()
        self.coursesChanged.emit()


class CourseDetailScreen(QWidget):
    backRequested = Signal()
    addSessionRequested = Signal(int)
    editSessionRequested = Signal(int)
    deleteSessionRequested = Signal(int)
    courseChanged = Signal()

    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.course_id: int | None = None
        self._year = 2026

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        top = QHBoxLayout()
        back = secondary_button("Επιστροφή στα μαθήματα")
        back.clicked.connect(self.backRequested.emit)
        top.addWidget(back)
        top.addStretch()
        self.add_button = primary_button("+ Καταχώριση")
        self.add_button.clicked.connect(self._emit_add)
        top.addWidget(self.add_button)
        root.addLayout(top)

        header = QHBoxLayout()
        self.swatch = ColorSwatch("#3D7A5E", 22)
        header.addWidget(self.swatch)
        titles = QVBoxLayout()
        self.title = section_title("Μάθημα")
        self.subtitle = muted_label("")
        titles.addWidget(self.title)
        titles.addWidget(self.subtitle)
        header.addLayout(titles, 1)
        header.addWidget(QLabel("Κατάσταση"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(COURSE_STATUSES)
        self.status_combo.currentTextChanged.connect(self._status_changed)
        header.addWidget(self.status_combo)
        self.delete_course_btn = danger_button("Διαγραφή μαθήματος")
        self.delete_course_btn.clicked.connect(self._delete_course)
        header.addWidget(self.delete_course_btn)
        root.addLayout(header)

        root.addWidget(muted_label("Ιστορικό εξεταστικών περιόδων"))
        self.history = QTableWidget(0, 5)
        self.history.setHorizontalHeaderLabels(
            ["Εξεταστική", "Έτος", "Ώρες", "Συνεδρίες", "Ημέρες"]
        )
        self.history.verticalHeader().setVisible(False)
        self.history.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.history.setMaximumHeight(160)
        root.addWidget(self.history)

        heat_panel = QFrame()
        heat_panel.setObjectName("Panel")
        heat_layout = QVBoxLayout(heat_panel)
        heat_header = QHBoxLayout()
        heat_header.addWidget(muted_label("Θερμοχάρτης μαθήματος"))
        heat_header.addStretch()
        heat_header.addWidget(HeatmapLegend())
        heat_layout.addLayout(heat_header)
        self.heatmap = ContributionHeatmap()
        heat_layout.addWidget(self.heatmap)
        root.addWidget(heat_panel)

        root.addWidget(muted_label("Ημερολόγιο συνεδριών"))
        self.sessions = QTableWidget(0, 7)
        self.sessions.setHorizontalHeaderLabels(
            ["Ημερομηνία", "Εξεταστική", "Διάστημα", "Διάρκεια", "Δυσκολία", "Τι διάβασα", "Ενέργειες"]
        )
        self.sessions.verticalHeader().setVisible(False)
        self.sessions.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.sessions.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.sessions.setColumnWidth(6, 220)
        root.addWidget(self.sessions, 1)

    def show_course(self, course_id: int, year: int) -> None:
        self.course_id = course_id
        self._year = year
        self.refresh()

    def refresh(self) -> None:
        if self.course_id is None:
            return
        course = self.db.get_course(self.course_id)
        if course is None:
            self.backRequested.emit()
            return
        self.swatch.set_color(course.color_hex)
        self.title.setText(course.name)
        lifetime = self.db.course_hours(course.id)
        current = self.db.course_hours(course.id, exam_year=self._year)
        self.subtitle.setText(
            f"{format_hours(current)} στο έτος {self._year}  ·  {format_hours(lifetime)} συνολικά"
        )
        self.status_combo.blockSignals(True)
        self.status_combo.setCurrentText(course.status)
        self.status_combo.blockSignals(False)

        history = self.db.course_period_history(course.id)
        self.history.setRowCount(len(history))
        for row, item in enumerate(history):
            self.history.setItem(row, 0, QTableWidgetItem(item["exam_period"]))
            self.history.setItem(row, 1, QTableWidgetItem(str(item["exam_year"])))
            self.history.setItem(row, 2, QTableWidgetItem(format_hours(item["hours"])))
            self.history.setItem(row, 3, QTableWidgetItem(str(item["sessions"])))
            self.history.setItem(row, 4, QTableWidgetItem(str(item["days"])))

        summaries = day_summaries(
            self.db, course_id=course.id, calendar_year=self._year
        )
        self.heatmap.set_year(self._year)
        self.heatmap.set_summaries(summaries)

        sessions = list(reversed(self.db.list_sessions(course_id=course.id)))
        self.sessions.setRowCount(len(sessions))
        for row, session in enumerate(sessions):
            self.sessions.setItem(row, 0, QTableWidgetItem(session.study_date))
            period_item = QTableWidgetItem(f"{session.exam_period} {session.exam_year}")
            self.sessions.setItem(row, 1, period_item)
            self.sessions.setItem(
                row, 2, QTableWidgetItem(f"{session.start_time}–{session.end_time}")
            )
            self.sessions.setItem(row, 3, QTableWidgetItem(format_hours(session.duration_hours)))
            self.sessions.setItem(
                row, 4, QTableWidgetItem(DIFFICULTY_LABELS.get(session.difficulty, ""))
            )
            self.sessions.setItem(row, 5, QTableWidgetItem(session.notes))
            actions = QWidget()
            box = QHBoxLayout(actions)
            box.setContentsMargins(4, 2, 4, 2)
            box.setSpacing(6)
            edit = secondary_button("Επεξεργασία")
            delete = danger_button("Διαγραφή")
            edit.setMinimumWidth(96)
            delete.setMinimumWidth(84)
            edit.clicked.connect(lambda _=False, sid=session.id: self.editSessionRequested.emit(sid))
            delete.clicked.connect(lambda _=False, sid=session.id: self.deleteSessionRequested.emit(sid))
            box.addWidget(edit)
            box.addWidget(delete)
            self.sessions.setCellWidget(row, 6, actions)
            self.sessions.setRowHeight(row, 42)

    def _emit_add(self) -> None:
        if self.course_id is not None:
            self.addSessionRequested.emit(self.course_id)

    def _status_changed(self, status: str) -> None:
        if self.course_id is None:
            return
        try:
            self.db.update_course(self.course_id, status=status)
        except DatabaseError as exc:
            QMessageBox.warning(self, "Μάθημα", str(exc))
            return
        self.courseChanged.emit()

    def _delete_course(self) -> None:
        if self.course_id is None:
            return
        course = self.db.get_course(self.course_id)
        if course is None:
            return
        answer = QMessageBox.question(
            self,
            "Διαγραφή μαθήματος",
            f"Να διαγραφεί το μάθημα «{course.name}» και όλες οι συνεδρίες του;",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_course(self.course_id)
        self.courseChanged.emit()
        self.backRequested.emit()
