"""Exam planning and pass-progress page."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from studytracker.database import Database, DatabaseError
from studytracker.plan import (
    passed_groups,
    passed_progress_label,
    passed_standing_label,
    remaining_groups,
    remaining_standing_label,
)
from studytracker.ui.courses import _apply_course_dialog
from studytracker.ui.dialogs import CourseDialog
from studytracker.ui.widgets import (
    ColorSwatch,
    format_hours,
    ghost_button,
    muted_label,
    section_title,
    subsection_title,
)


class PlanScreen(QWidget):
    courseOpened = Signal(int)
    coursesChanged = Signal()

    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._today: date | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(section_title("Plan"))
        titles.addWidget(
            muted_label("Remaining sittings, study load, and courses already passed.")
        )
        header.addLayout(titles, 1)
        root.addLayout(header)

        self.progress_label = QLabel("")
        self.progress_label.setObjectName("CompletionLine")
        root.addWidget(self.progress_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(0, 4, 8, 8)
        self._body_layout.setSpacing(10)
        scroll.setWidget(self._body)
        root.addWidget(scroll, 1)

        hint = muted_label(
            "Double-click a course to open its history page. Use Edit to record a pass, target sitting, or status."
        )
        root.addWidget(hint)

    def set_today(self, today: date | None) -> None:
        self._today = today

    def refresh(self) -> None:
        courses = self.db.list_courses()
        hours_by_id = {course.id: self.db.course_hours(course.id) for course in courses}
        today = self._today or date.today()
        self.progress_label.setText(passed_progress_label(courses))

        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        remaining = remaining_groups(courses, hours_by_id, today=today)
        passed = passed_groups(courses)

        self._body_layout.addWidget(subsection_title("Still to sit"))
        if remaining:
            for group in remaining:
                self._body_layout.addWidget(self._group_block(group, passed=False, hours_by_id=hours_by_id))
        else:
            self._body_layout.addWidget(muted_label("No remaining courses."))

        self._body_layout.addWidget(subsection_title("Passed"))
        if passed:
            for group in passed:
                self._body_layout.addWidget(self._group_block(group, passed=True, hours_by_id=hours_by_id))
        else:
            self._body_layout.addWidget(muted_label("No passed courses yet."))

        self._body_layout.addStretch()

    def _group_block(
        self,
        group: dict,
        *,
        passed: bool,
        hours_by_id: dict[int, float],
    ) -> QWidget:
        panel = QFrame()
        panel.setObjectName("Panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        title = QLabel(group["title"])
        title.setObjectName("PlanGroupTitle")
        if group.get("overdue"):
            title.setProperty("tone", "negative")
        layout.addWidget(title)

        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(
            ["", "Course", "Standing" if not passed else "Passed in", "Hours studied", ""]
        )
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header = table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(0, 48)
        table.setColumnWidth(4, 72)

        members = group["courses"]
        table.setRowCount(len(members))
        for row, course in enumerate(members):
            swatch_host = QWidget()
            swatch_layout = QHBoxLayout(swatch_host)
            swatch_layout.setContentsMargins(10, 4, 10, 4)
            swatch = ColorSwatch(course.color_hex, 16)
            swatch_layout.addWidget(swatch)
            swatch_layout.addStretch()
            table.setCellWidget(row, 0, swatch_host)

            name_item = QTableWidgetItem(course.name)
            name_item.setData(Qt.ItemDataRole.UserRole, course.id)
            table.setItem(row, 1, name_item)
            standing = passed_standing_label(course) if passed else remaining_standing_label(course)
            table.setItem(row, 2, QTableWidgetItem(standing))
            table.setItem(row, 3, QTableWidgetItem(format_hours(hours_by_id.get(course.id, 0.0))))

            actions = QWidget()
            action_layout = QHBoxLayout(actions)
            action_layout.setContentsMargins(4, 2, 4, 2)
            edit_btn = ghost_button("Edit")
            edit_btn.clicked.connect(lambda _=False, cid=course.id: self._edit_course(cid))
            action_layout.addWidget(edit_btn)
            table.setCellWidget(row, 4, actions)
            table.setRowHeight(row, 40)

        table.cellDoubleClicked.connect(lambda row, _column, host=table: self._open_row(host, row))
        table.cellClicked.connect(lambda row, column, host=table: self._maybe_open_row(host, row, column))
        self._fit_table(table)
        layout.addWidget(table)
        return panel

    def _fit_table(self, table: QTableWidget) -> None:
        rows = table.rowCount()
        header_h = max(table.horizontalHeader().height(), 28)
        height = header_h + max(rows, 1) * 40 + 4
        table.setFixedHeight(height)

    def _open_row(self, table: QTableWidget, row: int) -> None:
        item = table.item(row, 1)
        if item:
            self.courseOpened.emit(int(item.data(Qt.ItemDataRole.UserRole)))

    def _maybe_open_row(self, table: QTableWidget, row: int, column: int) -> None:
        if column == 4:
            return
        self._open_row(table, row)

    def _edit_course(self, course_id: int) -> None:
        course = self.db.get_course(course_id)
        if course is None:
            return
        dialog = CourseDialog(
            self,
            title="Edit course",
            name=course.name,
            color=course.color_hex,
            status=course.status,
            passed_period=course.passed_period,
            passed_year=course.passed_year,
            passed_date=course.passed_date,
            target_period=course.target_period,
            target_year=course.target_year,
            failed_period=course.failed_period,
            failed_year=course.failed_year,
            semester=course.semester,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            _apply_course_dialog(self.db, course.id, dialog.values())
        except DatabaseError as exc:
            QMessageBox.warning(self, "Course", str(exc))
            return
        self.refresh()
        self.coursesChanged.emit()
