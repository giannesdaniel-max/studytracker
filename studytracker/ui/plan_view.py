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

from studytracker.consistency import course_issues
from studytracker.constants import is_course_passed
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
        self.review_label = muted_label("")
        self.review_label.setWordWrap(True)
        self.review_label.setVisible(False)
        root.addWidget(self.review_label)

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
        hint.setWordWrap(True)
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
        review_count = sum(1 for course in courses if course_issues(course, today))
        if review_count:
            noun = "course needs" if review_count == 1 else "courses need"
            self.review_label.setText(
                f"{review_count} {noun} a sitting review. Stored values are unchanged until you save a correction."
            )
            self.review_label.setVisible(True)
        else:
            self.review_label.setVisible(False)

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
        if group.get("overdue") and not passed:
            overdue_note = muted_label(
                "This sitting has ended. Record a retake to keep Not passed in and the next target in step. Nothing is changed until you save."
            )
            overdue_note.setWordWrap(True)
            layout.addWidget(overdue_note)

        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(
            ["", "Course", "Standing" if not passed else "Passed in", "Hours studied", ""]
        )
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        header = table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(0, 48)
        action_width = 210 if group.get("overdue") and not passed else 72
        table.setColumnWidth(4, action_width)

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
            action_layout.setSpacing(2)
            if group.get("overdue") and not passed and not is_course_passed(course.status):
                retake_btn = ghost_button("Record retake")
                retake_btn.clicked.connect(lambda _=False, cid=course.id: self._record_retake(cid))
                action_layout.addWidget(retake_btn)
            edit_btn = ghost_button("Edit")
            edit_btn.clicked.connect(lambda _=False, cid=course.id: self._edit_course(cid))
            action_layout.addWidget(edit_btn)
            table.setCellWidget(row, 4, actions)
            table.setRowHeight(row, 40)

        table.cellDoubleClicked.connect(lambda row, _column, host=table: self._open_row(host, row))
        table.cellClicked.connect(lambda row, column, host=table: self._maybe_open_row(host, row, column))
        table.resizeColumnToContents(2)
        table.resizeColumnToContents(3)
        table.setColumnWidth(4, action_width)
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

    def _course_dialog(self, course, *, record_overdue_retake: bool = False) -> CourseDialog:
        return CourseDialog(
            self,
            title="Record retake" if record_overdue_retake else "Edit course",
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
            today=self._today or date.today(),
            record_overdue_retake=record_overdue_retake,
        )

    def _record_retake(self, course_id: int) -> None:
        course = self.db.get_course(course_id)
        if course is None:
            return
        dialog = self._course_dialog(course, record_overdue_retake=True)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            _apply_course_dialog(self.db, course.id, dialog.values())
        except DatabaseError as exc:
            QMessageBox.warning(self, "Course", str(exc))
            return
        self.refresh()
        self.coursesChanged.emit()

    def _edit_course(self, course_id: int) -> None:
        course = self.db.get_course(course_id)
        if course is None:
            return
        dialog = self._course_dialog(course)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            _apply_course_dialog(self.db, course.id, dialog.values())
        except DatabaseError as exc:
            QMessageBox.warning(self, "Course", str(exc))
            return
        self.refresh()
        self.coursesChanged.emit()
