"""Course list and per-course history page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from datetime import date

from studytracker.consistency import course_issues
from studytracker.constants import (
    COURSE_PASS_FILTERS,
    DIFFICULTY_LABELS,
    FILTER_ALL,
    FILTER_NOT_PASSED,
    FILTER_PASSED,
    FILTER_RETAKE,
    format_semester,
    is_all_periods,
    is_course_passed,
    is_course_retake,
)
from studytracker.database import Database, DatabaseError
from studytracker.models import format_course_standing
from studytracker.sittings import heatmap_span_for_view
from studytracker.stats import day_summaries
from studytracker.timeutil import format_table_date
from studytracker.ui.dialogs import CourseDialog
from studytracker.ui.heatmap import ContributionHeatmap, HeatmapLegend
from studytracker.ui.widgets import (
    ColorSwatch,
    danger_button,
    format_hours,
    ghost_button,
    ghost_danger_button,
    muted_label,
    primary_button,
    secondary_button,
    section_title,
)


def _apply_course_dialog(db: Database, course_id: int | None, payload: dict):
    fields = dict(
        passed_period=payload["passed_period"],
        passed_year=payload["passed_year"],
        passed_date=payload["passed_date"],
        target_period=payload["target_period"],
        target_year=payload["target_year"],
        failed_period=payload["failed_period"],
        failed_year=payload["failed_year"],
        semester=payload.get("semester"),
    )
    if course_id is None:
        return db.add_course(payload["name"], payload["color"], payload["status"], **fields)
    return db.update_course(
        course_id,
        name=payload["name"],
        color_hex=payload["color"],
        status=payload["status"],
        **fields,
    )


class CoursesScreen(QWidget):
    courseOpened = Signal(int)
    coursesChanged = Signal()

    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._period = FILTER_ALL
        self._year: int | None = 2026
        self._pass_filter = FILTER_ALL

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(18, 16, 18, 16)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(section_title("Courses"))
        subtitle = muted_label("Each course keeps a full history by examination period.")
        subtitle.setWordWrap(True)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        add = primary_button("+ New Course")
        add.clicked.connect(self._add_course)
        header.addWidget(add)
        root.addLayout(header)

        filters_host = QWidget()
        filters = QGridLayout(filters_host)
        filters.setContentsMargins(0, 0, 0, 0)
        filters.setHorizontalSpacing(6)
        filters.setVerticalSpacing(6)
        self.pass_group = QButtonGroup(self)
        self.pass_group.setExclusive(True)
        self._pass_buttons: dict[str, QPushButton] = {}
        for index, label in enumerate(COURSE_PASS_FILTERS):
            button = QPushButton(label)
            button.setObjectName("FilterButton")
            button.setCheckable(True)
            self.pass_group.addButton(button)
            button.clicked.connect(self.refresh)
            filters.addWidget(button, index // 2, index % 2)
            self._pass_buttons[label] = button
        self._pass_buttons[FILTER_ALL].setChecked(True)
        root.addWidget(filters_host)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["", "Course", "Semester", "Status", "Period hours", "Lifetime hours", ""]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 36)
        self.table.setColumnWidth(6, 168)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.table.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.table.setWordWrap(True)
        self.table.cellDoubleClicked.connect(self._open_row)
        root.addWidget(self.table, 1)

        hint = muted_label("Double-click a course to open its history page. Use Edit to change the name, semester, or status.")
        hint.setWordWrap(True)
        root.addWidget(hint)
        scroll.setWidget(body)
        outer.addWidget(scroll)

    def set_context(self, period: str, year: int | None) -> None:
        self._period = period
        self._year = year
        self.refresh()

    def current_pass_filter(self) -> str:
        for label, button in self._pass_buttons.items():
            if button.isChecked():
                return label
        return FILTER_ALL

    def refresh(self) -> None:
        selected = self.current_pass_filter()
        courses = []
        for course in self.db.list_courses():
            if selected == FILTER_PASSED and not is_course_passed(course.status):
                continue
            if selected == FILTER_NOT_PASSED and course.status != "Not passed yet":
                continue
            if selected == FILTER_RETAKE and not is_course_retake(course.status):
                continue
            courses.append(course)
        self.table.clearContents()
        self.table.setRowCount(len(courses))
        for row, course in enumerate(courses):
            swatch_host = QWidget()
            swatch_layout = QHBoxLayout(swatch_host)
            swatch_layout.setContentsMargins(10, 4, 10, 4)
            swatch = ColorSwatch(course.color_hex, 16)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setToolTip("Edit course colour")
            swatch.clicked.connect(lambda cid=course.id: self._edit_course(cid))
            swatch_layout.addWidget(swatch)
            swatch_layout.addStretch()
            self.table.setCellWidget(row, 0, swatch_host)

            name_item = QTableWidgetItem(course.name)
            name_item.setData(Qt.ItemDataRole.UserRole, course.id)
            self.table.setItem(row, 1, name_item)
            semester_item = QTableWidgetItem(format_semester(course.semester))
            semester_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 2, semester_item)
            lifetime = self.db.course_hours(course.id)
            target_hours = None
            if course.target_period and course.target_year:
                target_hours = self.db.course_hours(
                    course.id,
                    exam_period=course.target_period,
                    exam_year=course.target_year,
                )
            standing = format_course_standing(
                course,
                lifetime_hours=lifetime,
                target_period_hours=target_hours,
            )
            if course_issues(course, date.today()):
                standing = f"{standing} · review"
            self.table.setItem(row, 3, QTableWidgetItem(standing))

            period_hours = self.db.course_hours(
                course.id,
                exam_period=None if is_all_periods(self._period) else self._period,
                exam_year=self._year,
            )
            self.table.setItem(row, 4, QTableWidgetItem(format_hours(period_hours)))
            self.table.setItem(row, 5, QTableWidgetItem(format_hours(lifetime)))

            actions = QWidget()
            action_layout = QHBoxLayout(actions)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(2)
            open_btn = ghost_button("Open")
            edit_btn = ghost_button("Edit")
            delete_btn = ghost_danger_button("Delete")
            open_btn.clicked.connect(lambda _=False, cid=course.id: self.courseOpened.emit(cid))
            edit_btn.clicked.connect(lambda _=False, cid=course.id: self._edit_course(cid))
            delete_btn.clicked.connect(lambda _=False, cid=course.id: self._delete_course(cid))
            action_layout.addWidget(open_btn)
            action_layout.addWidget(edit_btn)
            action_layout.addWidget(delete_btn)
            self.table.setCellWidget(row, 6, actions)
            self.table.setRowHeight(row, 44)
        self.table.setColumnWidth(0, 36)
        self.table.setColumnWidth(6, 168)

    def _open_row(self, row: int, _column: int) -> None:
        item = self.table.item(row, 1)
        if item:
            self.courseOpened.emit(int(item.data(Qt.ItemDataRole.UserRole)))

    def _add_course(self) -> None:
        used = [course.color_hex for course in self.db.list_courses()]
        dialog = CourseDialog(self, used_colors=used)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        payload = dialog.values()
        try:
            _apply_course_dialog(self.db, None, payload)
        except DatabaseError as exc:
            QMessageBox.warning(self, "Course", str(exc))
            return
        self.refresh()
        self.coursesChanged.emit()

    def _delete_course(self, course_id: int) -> None:
        course = self.db.get_course(course_id)
        if course is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete course",
            f"Delete the course “{course.name}” and all of its sessions?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete_course(course_id)
        except DatabaseError as exc:
            QMessageBox.warning(self, "Course", str(exc))
            return
        self.refresh()
        self.coursesChanged.emit()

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

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(18, 16, 18, 16)
        top = QHBoxLayout()
        back = secondary_button("Back")
        back.clicked.connect(self.backRequested.emit)
        top.addWidget(back)
        top.addStretch()
        self.add_button = primary_button("+ Log Study")
        self.add_button.clicked.connect(self._emit_add)
        top.addWidget(self.add_button)
        root.addLayout(top)

        header = QHBoxLayout()
        self.swatch = ColorSwatch("#3D7A5E", 22)
        self.swatch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.swatch.setToolTip("Edit course colour")
        self.swatch.clicked.connect(self._edit_course)
        header.addWidget(self.swatch)
        titles = QVBoxLayout()
        self.title = section_title("Course")
        self.title.setWordWrap(True)
        self.subtitle = muted_label("")
        self.subtitle.setWordWrap(True)
        self.standing = muted_label("")
        self.standing.setWordWrap(True)
        self.issue_note = muted_label("")
        self.issue_note.setWordWrap(True)
        self.issue_note.setVisible(False)
        titles.addWidget(self.title)
        titles.addWidget(self.subtitle)
        titles.addWidget(self.standing)
        titles.addWidget(self.issue_note)
        header.addLayout(titles, 1)
        root.addLayout(header)
        actions = QHBoxLayout()
        self.edit_course_btn = ghost_button("Edit course")
        self.edit_course_btn.clicked.connect(self._edit_course)
        self.delete_course_btn = danger_button("Delete course")
        self.delete_course_btn.clicked.connect(self._delete_course)
        actions.addWidget(self.edit_course_btn)
        actions.addWidget(self.delete_course_btn)
        actions.addStretch()
        root.addLayout(actions)

        history_label = muted_label("Examination period history")
        history_label.setWordWrap(True)
        root.addWidget(history_label)
        self.history = QTableWidget(0, 5)
        self.history.setHorizontalHeaderLabels(
            ["Period", "Year", "Hours", "Sessions", "Days"]
        )
        self.history.verticalHeader().setVisible(False)
        self.history.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.history.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(self.history)

        heat_panel = QFrame()
        heat_panel.setObjectName("Panel")
        heat_layout = QVBoxLayout(heat_panel)
        heat_header = QHBoxLayout()
        heat_header.addWidget(muted_label("Course heatmap"))
        heat_header.addStretch()
        heat_layout.addLayout(heat_header)
        self.legend = HeatmapLegend(base_color="#3D7A5E")
        heat_layout.addWidget(self.legend)
        self.heatmap = ContributionHeatmap()
        heat_scroll = QScrollArea()
        heat_scroll.setWidgetResizable(False)
        heat_scroll.setFrameShape(QFrame.Shape.NoFrame)
        heat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        heat_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        heat_scroll.setWidget(self.heatmap)
        heat_scroll.setMinimumHeight(150)
        heat_layout.addWidget(heat_scroll)
        root.addWidget(heat_panel)

        ledger_label = muted_label("Session ledger")
        ledger_label.setWordWrap(True)
        root.addWidget(ledger_label)
        self.sessions = QTableWidget(0, 7)
        self.sessions.setHorizontalHeaderLabels(
            ["Date", "Period", "Interval", "Duration", "Difficulty", "Notes", "Actions"]
        )
        self.sessions.verticalHeader().setVisible(False)
        self.sessions.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sessions.setAlternatingRowColors(True)
        header = self.sessions.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.sessions.setColumnWidth(4, 128)
        self.sessions.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.sessions.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.sessions.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.sessions.setWordWrap(True)
        root.addWidget(self.sessions, 1)
        scroll.setWidget(body)
        outer.addWidget(scroll)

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
        self.legend.set_base_color(course.color_hex)
        self.title.setText(course.name)
        lifetime = self.db.course_hours(course.id)
        current = self.db.course_hours(course.id, exam_year=self._year)
        self.subtitle.setText(
            f"{format_hours(current)} in {self._year}  ·  {format_hours(lifetime)} lifetime"
        )
        target_hours = None
        if course.target_period and course.target_year:
            target_hours = self.db.course_hours(
                course.id,
                exam_period=course.target_period,
                exam_year=course.target_year,
            )
        standing = format_course_standing(
            course,
            lifetime_hours=lifetime,
            target_period_hours=target_hours,
        )
        issues = course_issues(course, date.today())
        self.standing.setText(standing)
        if issues:
            self.issue_note.setText(issues[0].message)
            self.issue_note.setVisible(True)
        else:
            self.issue_note.setVisible(False)

        history = self.db.course_period_history(course.id)
        self.history.setRowCount(len(history))
        for row, item in enumerate(history):
            self.history.setItem(row, 0, QTableWidgetItem(item["exam_period"]))
            self.history.setItem(row, 1, QTableWidgetItem(str(item["exam_year"])))
            self.history.setItem(row, 2, QTableWidgetItem(format_hours(item["hours"])))
            self.history.setItem(row, 3, QTableWidgetItem(str(item["sessions"])))
            self.history.setItem(row, 4, QTableWidgetItem(str(item["days"])))
            self.history.setRowHeight(row, 32)
        self._fit_history_table()

        summaries = day_summaries(self.db, course_id=course.id)
        start, end = heatmap_span_for_view("All", self._year)
        self.heatmap.set_range(start, end)
        self.heatmap.resize(self.heatmap.sizeHint())
        self.heatmap.set_summaries(summaries)

        sessions = list(reversed(self.db.list_sessions(course_id=course.id)))
        self.sessions.setRowCount(len(sessions))
        for row, session in enumerate(sessions):
            self.sessions.setItem(row, 0, QTableWidgetItem(format_table_date(session.study_date)))
            period_item = QTableWidgetItem(f"{session.exam_period} {session.exam_year}")
            self.sessions.setItem(row, 1, period_item)
            self.sessions.setItem(
                row, 2, QTableWidgetItem(f"{session.start_time}–{session.end_time}")
            )
            self.sessions.setItem(row, 3, QTableWidgetItem(format_hours(session.duration_hours)))
            difficulty_item = QTableWidgetItem(DIFFICULTY_LABELS.get(session.difficulty, ""))
            difficulty_item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            self.sessions.setItem(row, 4, difficulty_item)
            self.sessions.setItem(row, 5, QTableWidgetItem(session.notes))
            actions = QWidget()
            box = QHBoxLayout(actions)
            box.setContentsMargins(4, 2, 4, 2)
            box.setSpacing(2)
            edit = ghost_button("Edit")
            delete = ghost_danger_button("Delete")
            edit.clicked.connect(lambda _=False, sid=session.id: self.editSessionRequested.emit(sid))
            delete.clicked.connect(lambda _=False, sid=session.id: self.deleteSessionRequested.emit(sid))
            box.addWidget(edit)
            box.addWidget(delete)
            self.sessions.setCellWidget(row, 6, actions)
            self.sessions.setRowHeight(row, 36)
        self.sessions.resizeColumnToContents(4)
        if self.sessions.columnWidth(4) < 128:
            self.sessions.setColumnWidth(4, 128)

    def _fit_history_table(self) -> None:
        rows = self.history.rowCount()
        header_h = max(self.history.horizontalHeader().height(), 28)
        row_h = 32
        frame = 4
        height = header_h + max(rows, 1) * row_h + frame
        self.history.setFixedHeight(min(height, 168))

    def _emit_add(self) -> None:
        if self.course_id is not None:
            self.addSessionRequested.emit(self.course_id)

    def _edit_course(self) -> None:
        if self.course_id is None:
            return
        course = self.db.get_course(self.course_id)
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
        self.courseChanged.emit()

    def _delete_course(self) -> None:
        if self.course_id is None:
            return
        course = self.db.get_course(self.course_id)
        if course is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete course",
            f"Delete the course “{course.name}” and all of its sessions?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_course(self.course_id)
        self.courseChanged.emit()
        self.backRequested.emit()
