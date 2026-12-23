"""Dialogs for logging a session and creating a course."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import (
    COURSE_PALETTE,
    COURSE_SEMESTERS,
    COURSE_STATUS_PASSED,
    COURSE_STATUS_RETAKE,
    COURSE_STATUSES,
    DEFAULT_COURSE_STATUS,
    DEFAULT_EXAM_PERIOD,
    DIFFICULTY_LABELS,
    EXAM_PERIODS,
    SEMESTER_UNSET_LABEL,
    is_course_passed,
    is_course_retake,
    next_palette_color,
    normalize_course_status,
    normalize_exam_period,
    normalize_hex_color,
    normalize_semester,
)
from studytracker.database import Database, DatabaseError
from studytracker.models import Session
from studytracker.timeutil import HALF_HOUR_TIMES, TimeValidationError, duration_hours, format_decimal
from studytracker.ui.widgets import (
    ColorChipButton,
    ColorSwatch,
    muted_label,
    primary_button,
    secondary_button,
)


def default_target_period_year(today: date | None = None) -> tuple[str, int]:
    today = today or date.today()
    if today.month <= 2:
        return "Winter", today.year
    if today.month <= 6:
        return "Spring", today.year
    if today.month <= 9:
        return "September", today.year
    return "Winter", today.year + 1


class CourseDialog(QDialog):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        title: str = "New course",
        name: str = "",
        color: str | None = None,
        status: str = DEFAULT_COURSE_STATUS,
        used_colors: list[str] | None = None,
        passed_period: str | None = None,
        passed_year: int | None = None,
        passed_date: str | None = None,
        target_period: str | None = None,
        target_year: int | None = None,
        failed_period: str | None = None,
        failed_year: int | None = None,
        semester: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumSize(520, 560)
        self.resize(520, 600)
        self._editing_existing = bool(name)
        initial = color or next_palette_color(used_colors)
        try:
            self._color = normalize_hex_color(initial)
        except ValueError:
            self._color = next_palette_color(used_colors)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Transport Phenomena II")
        self.name_edit.setText(name)
        self.status_combo = QComboBox()
        self.status_combo.addItems(COURSE_STATUSES)
        normalized_status = normalize_course_status(status)
        if normalized_status in COURSE_STATUSES:
            self.status_combo.setCurrentText(normalized_status)
        self.semester_combo = QComboBox()
        self.semester_combo.addItem(SEMESTER_UNSET_LABEL, None)
        for value in COURSE_SEMESTERS:
            self.semester_combo.addItem(str(value), value)
        try:
            semester_value = normalize_semester(semester)
        except ValueError:
            semester_value = None
        semester_index = self.semester_combo.findData(semester_value)
        self.semester_combo.setCurrentIndex(semester_index if semester_index >= 0 else 0)
        form.addRow("Name", self.name_edit)
        form.addRow("Semester", self.semester_combo)
        form.addRow("Status", self.status_combo)
        layout.addLayout(form)

        default_period, default_year = default_target_period_year()
        self.passed_box = QWidget()
        passed_form = QFormLayout(self.passed_box)
        passed_form.setContentsMargins(0, 0, 0, 0)
        passed_row = QHBoxLayout()
        self.passed_period_combo = QComboBox()
        self.passed_period_combo.addItem("Not recorded")
        self.passed_period_combo.addItems(EXAM_PERIODS)
        self.passed_year_spin = QSpinBox()
        self.passed_year_spin.setRange(1990, 2100)
        passed_period_value = normalize_exam_period(passed_period) if passed_period else None
        if passed_period_value in EXAM_PERIODS:
            self.passed_period_combo.setCurrentText(passed_period_value)
            self.passed_year_spin.setValue(int(passed_year or default_year))
        elif self._editing_existing:
            self.passed_period_combo.setCurrentText("Not recorded")
            self.passed_year_spin.setValue(int(passed_year or default_year))
        else:
            self.passed_period_combo.setCurrentText(default_period)
            self.passed_year_spin.setValue(int(passed_year or default_year))
        self.passed_period_combo.currentTextChanged.connect(self._sync_passed_year)
        passed_row.addWidget(self.passed_period_combo, 1)
        passed_row.addWidget(self.passed_year_spin)
        passed_form.addRow("Passed in", passed_row)
        date_row = QHBoxLayout()
        self.passed_date_check = QCheckBox("Exact date")
        self.passed_date_edit = QDateEdit()
        self.passed_date_edit.setCalendarPopup(True)
        self.passed_date_edit.setDisplayFormat("dd/MM/yyyy")
        self.passed_date_edit.setMinimumDate(QDate(1990, 1, 1))
        self.passed_date_edit.setMaximumDate(QDate.currentDate().addYears(1))
        if passed_date:
            self.passed_date_check.setChecked(True)
            self.passed_date_edit.setDate(QDate.fromString(passed_date, "yyyy-MM-dd"))
        else:
            self.passed_date_edit.setDate(QDate.currentDate())
        self.passed_date_check.toggled.connect(self.passed_date_edit.setEnabled)
        self.passed_date_edit.setEnabled(self.passed_date_check.isChecked())
        date_row.addWidget(self.passed_date_check)
        date_row.addWidget(self.passed_date_edit, 1)
        passed_form.addRow("Date", date_row)
        layout.addWidget(self.passed_box)

        self.target_box = QWidget()
        target_form = QFormLayout(self.target_box)
        target_form.setContentsMargins(0, 0, 0, 0)
        target_row = QHBoxLayout()
        self.target_period_combo = QComboBox()
        self.target_period_combo.addItem("Not set")
        self.target_period_combo.addItems(EXAM_PERIODS)
        self.target_year_spin = QSpinBox()
        self.target_year_spin.setRange(1990, 2100)
        target_period_value = normalize_exam_period(target_period) if target_period else None
        if target_period_value in EXAM_PERIODS:
            self.target_period_combo.setCurrentText(target_period_value)
            self.target_year_spin.setValue(int(target_year or default_year))
        elif self._editing_existing:
            self.target_period_combo.setCurrentText("Not set")
            self.target_year_spin.setValue(int(target_year or default_year))
        else:
            self.target_period_combo.setCurrentText(default_period)
            self.target_year_spin.setValue(int(target_year or default_year))
        self.target_period_combo.currentTextChanged.connect(self._sync_target_year)
        target_row.addWidget(self.target_period_combo, 1)
        target_row.addWidget(self.target_year_spin)
        target_form.addRow("Target sitting", target_row)
        layout.addWidget(self.target_box)

        self.failed_box = QWidget()
        failed_form = QFormLayout(self.failed_box)
        failed_form.setContentsMargins(0, 0, 0, 0)
        failed_row = QHBoxLayout()
        self.failed_period_combo = QComboBox()
        self.failed_period_combo.addItem("Not recorded")
        self.failed_period_combo.addItems(EXAM_PERIODS)
        self.failed_year_spin = QSpinBox()
        self.failed_year_spin.setRange(1990, 2100)
        failed_period_value = normalize_exam_period(failed_period) if failed_period else None
        if failed_period_value in EXAM_PERIODS:
            self.failed_period_combo.setCurrentText(failed_period_value)
            self.failed_year_spin.setValue(int(failed_year or default_year))
        else:
            self.failed_period_combo.setCurrentText("Not recorded")
            self.failed_year_spin.setValue(int(failed_year or default_year))
        self.failed_period_combo.currentTextChanged.connect(self._sync_failed_year)
        failed_row.addWidget(self.failed_period_combo, 1)
        failed_row.addWidget(self.failed_year_spin)
        failed_form.addRow("Not passed in", failed_row)
        layout.addWidget(self.failed_box)
        self._sync_failed_year(self.failed_period_combo.currentText())
        self._sync_passed_year(self.passed_period_combo.currentText())
        self._sync_target_year(self.target_period_combo.currentText())

        self.status_combo.currentTextChanged.connect(self._sync_status_fields)
        self._sync_status_fields(self.status_combo.currentText())

        layout.addWidget(muted_label("Course colour"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        grid.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._color_buttons: list[ColorChipButton] = []
        columns = 6
        for index, (swatch_name, hex_color) in enumerate(COURSE_PALETTE):
            button = ColorChipButton(hex_color, swatch_name)
            button.clicked.connect(lambda _=False, c=hex_color, b=button: self._pick_color(c, b))
            grid.addWidget(button, index // columns, index % columns)
            self._color_buttons.append(button)
        layout.addLayout(grid)
        layout.addSpacing(8)

        preview = QHBoxLayout()
        preview.setSpacing(8)
        self.preview_swatch = ColorSwatch(self._color, 22)
        self.preview_hex = QLabel(self._color)
        self.preview_hex.setObjectName("Muted")
        self.custom_button = secondary_button("Custom…")
        self.custom_button.clicked.connect(self._pick_custom_color)
        preview.addWidget(self.preview_swatch)
        preview.addWidget(self.preview_hex)
        preview.addStretch()
        preview.addWidget(self.custom_button)
        layout.addLayout(preview)
        layout.addSpacing(12)
        self._sync_selection()

        buttons = QDialogButtonBox()
        save = primary_button("Save")
        cancel = secondary_button("Cancel")
        buttons.addButton(save, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(cancel, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self, color: str, chosen: ColorChipButton) -> None:
        self._apply_color(color)

    def _pick_custom_color(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._color), self, "Custom course colour")
        if chosen.isValid():
            self._apply_color(chosen.name())

    def _apply_color(self, color: str) -> None:
        self._color = normalize_hex_color(color)
        self.preview_swatch.set_color(self._color)
        self.preview_hex.setText(self._color)
        self._sync_selection()

    def _sync_selection(self) -> None:
        selected = self._color.upper()
        for button in self._color_buttons:
            button.set_selected(button.color().upper() == selected)

    def _sync_failed_year(self, period: str) -> None:
        self.failed_year_spin.setEnabled(period in EXAM_PERIODS)

    def _sync_passed_year(self, period: str) -> None:
        self.passed_year_spin.setEnabled(period in EXAM_PERIODS)

    def _sync_target_year(self, period: str) -> None:
        self.target_year_spin.setEnabled(period in EXAM_PERIODS)

    def _sync_status_fields(self, status: str) -> None:
        passed = is_course_passed(status)
        retake = is_course_retake(status)
        self.passed_box.setVisible(passed)
        self.target_box.setVisible(not passed)
        self.failed_box.setVisible(retake)

    def values(self) -> dict:
        status = normalize_course_status(self.status_combo.currentText())
        payload = {
            "name": self.name_edit.text().strip(),
            "color": self._color,
            "status": status,
            "semester": self.semester_combo.currentData(),
            "passed_period": None,
            "passed_year": None,
            "passed_date": None,
            "target_period": None,
            "target_year": None,
            "failed_period": None,
            "failed_year": None,
        }
        if status == COURSE_STATUS_PASSED:
            passed = self.passed_period_combo.currentText()
            if passed in EXAM_PERIODS:
                payload["passed_period"] = passed
                payload["passed_year"] = int(self.passed_year_spin.value())
            if self.passed_date_check.isChecked():
                qdate = self.passed_date_edit.date()
                payload["passed_date"] = f"{qdate.year():04d}-{qdate.month():02d}-{qdate.day():02d}"
        else:
            target = self.target_period_combo.currentText()
            if target in EXAM_PERIODS:
                payload["target_period"] = target
                payload["target_year"] = int(self.target_year_spin.value())
        if status == COURSE_STATUS_RETAKE:
            failed = self.failed_period_combo.currentText()
            if failed in EXAM_PERIODS:
                payload["failed_period"] = failed
                payload["failed_year"] = int(self.failed_year_spin.value())
        return payload


class SessionDialog(QDialog):
    def __init__(
        self,
        db: Database,
        parent: QWidget | None = None,
        *,
        session: Session | None = None,
        preset_course_id: int | None = None,
        preset_date: str | None = None,
        preset_period: str | None = None,
        preset_year: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.session = session
        self.setWindowTitle("Edit session" if session else "Log Study")
        self.setModal(True)
        self.resize(560, 500)

        layout = QVBoxLayout(self)
        heading = QLabel("Edit session" if session else "Log Study")
        heading.setObjectName("SectionTitle")
        layout.addWidget(heading)
        layout.addWidget(muted_label("Times are entered in half-hour steps. Backdated entries are allowed."))

        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(12)
        course_row = QHBoxLayout()
        self.course_combo = QComboBox()
        self._reload_courses(preset_course_id or (session.course_id if session else None))
        new_course = secondary_button("+ New Course")
        new_course.clicked.connect(self._create_course)
        course_row.addWidget(self.course_combo, 1)
        course_row.addWidget(new_course)
        form.addRow("Course", course_row)

        period_row = QHBoxLayout()
        self.period_combo = QComboBox()
        self.period_combo.addItems(EXAM_PERIODS)
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1990, 2100)
        period_row.addWidget(self.period_combo, 1)
        period_row.addWidget(self.year_spin)
        form.addRow("Period / Year", period_row)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")
        self.date_edit.setMaximumDate(QDate.currentDate().addYears(1))
        self.date_edit.setMinimumDate(QDate(1990, 1, 1))
        form.addRow("Date", self.date_edit)

        time_row = QHBoxLayout()
        self.start_combo = QComboBox()
        self.end_combo = QComboBox()
        self.start_combo.addItems(HALF_HOUR_TIMES)
        self.end_combo.addItems(HALF_HOUR_TIMES)
        self.start_combo.currentTextChanged.connect(self._refresh_duration)
        self.end_combo.currentTextChanged.connect(self._refresh_duration)
        time_row.addWidget(QLabel("Start"))
        time_row.addWidget(self.start_combo)
        time_row.addWidget(QLabel("End"))
        time_row.addWidget(self.end_combo)
        self.duration_label = QLabel("Duration: —")
        self.duration_label.setObjectName("DurationLabel")
        time_row.addWidget(self.duration_label)
        time_row.addStretch()
        form.addRow("Hours", time_row)

        diff_row = QHBoxLayout()
        self.diff_group = QButtonGroup(self)
        self.diff_group.setExclusive(True)
        self._diff_buttons: dict[int, QPushButton] = {}
        for value, label in DIFFICULTY_LABELS.items():
            button = QPushButton(label)
            button.setObjectName("DifficultyButton")
            button.setCheckable(True)
            self.diff_group.addButton(button, value)
            diff_row.addWidget(button)
            self._diff_buttons[value] = button
        form.addRow("Difficulty", diff_row)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText(
            "e.g. Ch. 4 — Heat transfer coefficients, problems 1–5"
        )
        self.notes_edit.setFixedHeight(110)
        form.addRow("Notes", self.notes_edit)
        layout.addLayout(form)
        layout.addStretch()

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = secondary_button("Cancel")
        save = primary_button("Save")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        self._apply_presets(session, preset_date, preset_period, preset_year)
        self._refresh_duration()

    def _reload_courses(self, selected_id: int | None = None) -> None:
        self.course_combo.clear()
        courses = self.db.list_courses()
        for course in courses:
            self.course_combo.addItem(course.name, course.id)
        if selected_id is not None:
            index = self.course_combo.findData(selected_id)
            if index >= 0:
                self.course_combo.setCurrentIndex(index)

    def _apply_presets(
        self,
        session: Session | None,
        preset_date: str | None,
        preset_period: str | None,
        preset_year: int | None,
    ) -> None:
        today = date.today()
        if session:
            period = normalize_exam_period(session.exam_period) or DEFAULT_EXAM_PERIOD
            self.period_combo.setCurrentText(period)
            self.year_spin.setValue(session.exam_year)
            qdate = QDate.fromString(session.study_date, "yyyy-MM-dd")
            self.date_edit.setDate(qdate)
            self.start_combo.setCurrentText(session.start_time)
            self.end_combo.setCurrentText(session.end_time)
            self._diff_buttons[session.difficulty].setChecked(True)
            self.notes_edit.setPlainText(session.notes)
            return

        period = normalize_exam_period(preset_period) if preset_period else None
        if period not in EXAM_PERIODS:
            period = DEFAULT_EXAM_PERIOD
        self.period_combo.setCurrentText(period)
        self.year_spin.setValue(preset_year or today.year)
        if preset_date:
            self.date_edit.setDate(QDate.fromString(preset_date, "yyyy-MM-dd"))
        else:
            self.date_edit.setDate(QDate.currentDate())
        self.start_combo.setCurrentText("09:00")
        self.end_combo.setCurrentText("11:00")
        self._diff_buttons[2].setChecked(True)

    def _create_course(self) -> None:
        used = [course.color_hex for course in self.db.list_courses()]
        dialog = CourseDialog(self, used_colors=used)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        payload = dialog.values()
        try:
            course = self.db.add_course(
                payload["name"],
                payload["color"],
                payload["status"],
                passed_period=payload["passed_period"],
                passed_year=payload["passed_year"],
                passed_date=payload["passed_date"],
                target_period=payload["target_period"],
                target_year=payload["target_year"],
                failed_period=payload["failed_period"],
                failed_year=payload["failed_year"],
                semester=payload.get("semester"),
            )
        except DatabaseError as exc:
            QMessageBox.warning(self, "Course", str(exc))
            return
        self._reload_courses(course.id)

    def _refresh_duration(self) -> None:
        try:
            hours = duration_hours(self.start_combo.currentText(), self.end_combo.currentText())
            self.duration_label.setText(f"Duration: {format_decimal(hours)} h")
        except TimeValidationError:
            self.duration_label.setText("Duration: invalid interval")

    def _study_date(self) -> str:
        qdate = self.date_edit.date()
        return f"{qdate.year():04d}-{qdate.month():02d}-{qdate.day():02d}"

    def _submit(self) -> None:
        if self.course_combo.currentData() is None:
            QMessageBox.warning(self, "Log Study", "Create a course first.")
            return
        if self.diff_group.checkedId() < 1:
            QMessageBox.warning(self, "Log Study", "Select a difficulty level.")
            return
        try:
            duration_hours(self.start_combo.currentText(), self.end_combo.currentText())
        except TimeValidationError as exc:
            QMessageBox.warning(self, "Log Study", str(exc))
            return
        overlaps = self.db.find_overlapping_sessions(
            self._study_date(),
            self.start_combo.currentText(),
            self.end_combo.currentText(),
            exclude_id=self.session.id if self.session else None,
        )
        if overlaps:
            details = "; ".join(
                f"{item.course_name} {item.start_time}–{item.end_time}" for item in overlaps
            )
            answer = QMessageBox.question(
                self,
                "Overlapping hours",
                "This interval overlaps an existing session on the same day:\n"
                f"{details}\n\nSave anyway?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.accept()

    def payload(self) -> dict:
        return {
            "course_id": int(self.course_combo.currentData()),
            "exam_period": self.period_combo.currentText(),
            "exam_year": int(self.year_spin.value()),
            "study_date": self._study_date(),
            "start_time": self.start_combo.currentText(),
            "end_time": self.end_combo.currentText(),
            "difficulty": int(self.diff_group.checkedId()),
            "notes": self.notes_edit.toPlainText().strip(),
        }
