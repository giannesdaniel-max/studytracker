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
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from studytracker.consistency import CourseIssue, course_issues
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
from studytracker.models import Course, Session
from studytracker.sittings import (
    default_target_period_year,
    format_sitting,
    period_for_date,
    retake_targets,
    suggested_retake_target,
    suggested_target_from_semester,
)
from studytracker.timeutil import HALF_HOUR_TIMES, TimeValidationError, duration_hours, format_decimal
from studytracker.ui.widgets import (
    ColorChipButton,
    ColorSwatch,
    muted_label,
    primary_button,
    secondary_button,
)

__all__ = ["CourseDialog", "SessionDialog", "default_target_period_year"]


def _iso_from_qdate(qdate: QDate) -> str:
    return f"{qdate.year():04d}-{qdate.month():02d}-{qdate.day():02d}"


def _hint_label(text: str = "") -> QLabel:
    label = muted_label(text)
    label.setWordWrap(True)
    label.setVisible(bool(text))
    return label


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
        today: date | None = None,
        record_overdue_retake: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumSize(320, 280)
        self.resize(560, 560)
        self._today = today or date.today()
        self._editing_existing = bool(name)
        self._loading = True
        self._applying = False
        self._passed_manual = self._editing_existing
        self._target_manual = self._editing_existing
        self._failed_manual = self._editing_existing and bool(failed_period)
        self._original_status = normalize_course_status(status)
        self._original_target_period = normalize_exam_period(target_period) if target_period else None
        self._original_target_year = int(target_year) if target_year is not None else None
        self._original_failed_period = normalize_exam_period(failed_period) if failed_period else None
        self._original_failed_year = int(failed_year) if failed_year is not None else None
        initial = color or next_palette_color(used_colors)
        try:
            self._color = normalize_hex_color(initial)
        except ValueError:
            self._color = next_palette_color(used_colors)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setSpacing(8)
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

        self.issue_label = _hint_label()
        self.issue_label.setObjectName("Muted")
        layout.addWidget(self.issue_label)
        issue_actions = QHBoxLayout()
        issue_actions.setContentsMargins(0, 0, 0, 0)
        self.issue_action = secondary_button("Apply suggestion")
        self.issue_action.clicked.connect(self._apply_issue_suggestion)
        self.issue_action.setVisible(False)
        issue_actions.addWidget(self.issue_action)
        issue_actions.addStretch()
        self.issue_actions_host = QWidget()
        self.issue_actions_host.setLayout(issue_actions)
        self.issue_actions_host.setVisible(False)
        layout.addWidget(self.issue_actions_host)
        self._active_issue: CourseIssue | None = None

        default_period, default_year = default_target_period_year(self._today)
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
        self.passed_date_edit.setEnabled(self.passed_date_check.isChecked())
        date_row.addWidget(self.passed_date_check)
        date_row.addWidget(self.passed_date_edit, 1)
        passed_form.addRow("Date", date_row)
        self.passed_hint = _hint_label()
        passed_form.addRow("", self.passed_hint)
        self.passed_clear_hint = _hint_label()
        passed_form.addRow("", self.passed_clear_hint)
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
        target_row.addWidget(self.target_period_combo, 1)
        target_row.addWidget(self.target_year_spin)
        target_form.addRow("Target sitting", target_row)
        self.target_hint = _hint_label()
        target_form.addRow("", self.target_hint)
        self.retake_suggest_row = QWidget()
        suggest_layout = QHBoxLayout(self.retake_suggest_row)
        suggest_layout.setContentsMargins(0, 0, 0, 0)
        suggest_layout.setSpacing(8)
        self.retake_suggest_label = muted_label("Suggested retake")
        suggest_layout.addWidget(self.retake_suggest_label)
        self._retake_buttons: list[QPushButton] = []
        suggest_layout.addStretch()
        target_form.addRow("", self.retake_suggest_row)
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
        failed_row.addWidget(self.failed_period_combo, 1)
        failed_row.addWidget(self.failed_year_spin)
        failed_form.addRow("Not passed in", failed_row)
        self.failed_hint = _hint_label()
        failed_form.addRow("", self.failed_hint)
        layout.addWidget(self.failed_box)

        colour_label = muted_label("Course colour")
        colour_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout.addWidget(colour_label)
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
        self._sync_selection()

        buttons = QDialogButtonBox()
        save = primary_button("Save")
        cancel = secondary_button("Cancel")
        buttons.addButton(save, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(cancel, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        button_host = QWidget()
        button_row = QHBoxLayout(button_host)
        button_row.setContentsMargins(12, 8, 12, 12)
        button_row.addWidget(buttons)
        outer.addWidget(button_host)

        self.passed_period_combo.currentTextChanged.connect(self._on_passed_period_changed)
        self.passed_year_spin.valueChanged.connect(self._on_passed_year_changed)
        self.passed_date_check.toggled.connect(self._on_passed_date_toggled)
        self.passed_date_edit.dateChanged.connect(self._on_passed_date_changed)
        self.target_period_combo.currentTextChanged.connect(self._on_target_period_changed)
        self.target_year_spin.valueChanged.connect(self._on_target_year_changed)
        self.failed_period_combo.currentTextChanged.connect(self._on_failed_period_changed)
        self.failed_year_spin.valueChanged.connect(self._on_failed_year_changed)
        self.semester_combo.currentIndexChanged.connect(self._on_semester_changed)
        self.status_combo.currentTextChanged.connect(self._on_status_changed)

        self._sync_failed_year(self.failed_period_combo.currentText())
        self._sync_passed_year(self.passed_period_combo.currentText())
        self._sync_target_year(self.target_period_combo.currentText())
        self._sync_status_fields(self.status_combo.currentText())
        if not self._editing_existing:
            self._apply_new_course_target()
        if record_overdue_retake:
            self._prepare_overdue_retake()
        self._loading = False
        self._refresh_hints()
        self._refresh_issues()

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
        self.retake_suggest_row.setVisible(retake)

    def _set_hint(self, label: QLabel, text: str) -> None:
        label.setText(text)
        label.setVisible(bool(text))

    def _current_passed_sitting(self) -> tuple[str, int] | None:
        period = self.passed_period_combo.currentText()
        if period not in EXAM_PERIODS:
            return None
        return period, int(self.passed_year_spin.value())

    def _current_target_sitting(self) -> tuple[str, int] | None:
        period = self.target_period_combo.currentText()
        if period not in EXAM_PERIODS:
            return None
        return period, int(self.target_year_spin.value())

    def _current_failed_sitting(self) -> tuple[str, int] | None:
        period = self.failed_period_combo.currentText()
        if period not in EXAM_PERIODS:
            return None
        return period, int(self.failed_year_spin.value())

    def _set_passed_sitting(self, period: str, year: int) -> None:
        previous = self._applying
        self._applying = True
        self.passed_period_combo.setCurrentText(period)
        self.passed_year_spin.setValue(int(year))
        self._sync_passed_year(period)
        self._applying = previous

    def _set_target_sitting(self, period: str, year: int) -> None:
        previous = self._applying
        self._applying = True
        self.target_period_combo.setCurrentText(period)
        self.target_year_spin.setValue(int(year))
        self._sync_target_year(period)
        self._applying = previous

    def _set_failed_sitting(self, period: str, year: int) -> None:
        previous = self._applying
        self._applying = True
        self.failed_period_combo.setCurrentText(period)
        self.failed_year_spin.setValue(int(year))
        self._sync_failed_year(period)
        self._applying = previous

    def _apply_new_course_target(self) -> None:
        semester = self.semester_combo.currentData()
        suggested = suggested_target_from_semester(semester, self._today)
        if suggested is None:
            period, year = default_target_period_year(self._today)
            self._set_target_sitting(period, year)
            self._set_hint(
                self.target_hint,
                f"Filled automatically from today's date ({format_sitting(period, year)}).",
            )
            return
        self._set_target_sitting(suggested[0], suggested[1])
        self._set_hint(
            self.target_hint,
            (
                f"Filled automatically from semester {semester} "
                f"({format_sitting(suggested[0], suggested[1])})."
            ),
        )

    def _on_semester_changed(self, _index: int) -> None:
        if self._loading or self._applying or self._target_manual:
            self._refresh_hints()
            return
        if is_course_passed(self.status_combo.currentText()):
            return
        self._apply_new_course_target()
        self._refresh_issues()

    def _on_status_changed(self, status: str) -> None:
        self._sync_status_fields(status)
        if self._loading or self._applying:
            return
        if is_course_passed(status):
            self._suggest_passed_sitting()
        elif is_course_retake(status):
            self._suggest_retake_fields()
        elif not self._target_manual and not self._editing_existing:
            self._apply_new_course_target()
        self._refresh_hints()
        self._refresh_issues()

    def _suggest_passed_sitting(self) -> None:
        if self._passed_manual and self._current_passed_sitting() is not None:
            if self.passed_date_check.isChecked():
                self._fill_passed_from_date()
            return
        if self.passed_date_check.isChecked():
            self._fill_passed_from_date()
            return
        previous = None
        if self._original_target_period and self._original_target_year is not None:
            previous = (self._original_target_period, self._original_target_year)
        elif self._current_target_sitting() is not None:
            previous = self._current_target_sitting()
        if previous is None:
            period, year = default_target_period_year(self._today)
            previous = (period, year)
            source = "today's date"
        else:
            source = "the previous target sitting"
        self._passed_manual = False
        self._set_passed_sitting(previous[0], previous[1])
        self._set_hint(
            self.passed_hint,
            f"Filled automatically from {source} ({format_sitting(previous[0], previous[1])}).",
        )

    def _fill_passed_from_date(self) -> None:
        if self._passed_manual:
            return
        iso = _iso_from_qdate(self.passed_date_edit.date())
        period, year = period_for_date(iso)
        self._set_passed_sitting(period, year)
        self._set_hint(
            self.passed_hint,
            f"Filled automatically from the pass date ({format_sitting(period, year)}).",
        )

    def _on_passed_date_toggled(self, checked: bool) -> None:
        self.passed_date_edit.setEnabled(checked)
        if self._loading or self._applying:
            return
        if checked:
            self._passed_manual = False
            self._fill_passed_from_date()
        self._refresh_hints()
        self._refresh_issues()

    def _on_passed_date_changed(self, _qdate: QDate) -> None:
        if self._loading or self._applying or not self.passed_date_check.isChecked():
            return
        if not self._passed_manual:
            self._fill_passed_from_date()
        self._refresh_hints()
        self._refresh_issues()

    def _on_passed_period_changed(self, period: str) -> None:
        self._sync_passed_year(period)
        if not self._loading and not self._applying:
            self._passed_manual = True
            self._set_hint(self.passed_hint, "")
            self._refresh_issues()

    def _on_passed_year_changed(self, _value: int) -> None:
        if not self._loading and not self._applying:
            self._passed_manual = True
            self._set_hint(self.passed_hint, "")
            self._refresh_issues()

    def _suggest_retake_fields(self) -> None:
        failed = self._current_failed_sitting()
        if failed is None:
            previous = None
            if self._original_target_period and self._original_target_year is not None:
                previous = (self._original_target_period, self._original_target_year)
            elif self._current_target_sitting() is not None:
                previous = self._current_target_sitting()
            if previous is not None and not self._failed_manual:
                self._set_failed_sitting(previous[0], previous[1])
                self._failed_manual = False
                self._set_hint(
                    self.failed_hint,
                    (
                        "Filled automatically from the previous target sitting "
                        f"({format_sitting(previous[0], previous[1])})."
                    ),
                )
                failed = previous
        if failed is None:
            self._rebuild_retake_buttons()
            return
        suggested = suggested_retake_target(failed[0], failed[1], self._today)
        current_target = self._current_target_sitting()
        target_is_failed = current_target == failed
        if suggested and (not self._target_manual or target_is_failed or current_target is None):
            self._target_manual = False
            self._set_target_sitting(suggested[0], suggested[1])
            options = " or ".join(
                format_sitting(period, year) for period, year in retake_targets(failed[0], failed[1])
            )
            self._set_hint(
                self.target_hint,
                (
                    f"Filled automatically from the retake rule after {format_sitting(failed[0], failed[1])}: "
                    f"{options}."
                ),
            )
        self._rebuild_retake_buttons()

    def _prepare_overdue_retake(self) -> None:
        previous = self._applying
        self._applying = True
        self.status_combo.setCurrentText(COURSE_STATUS_RETAKE)
        self._applying = previous
        if self._original_target_period and self._original_target_year is not None:
            self._failed_manual = False
            self._target_manual = False
            self._set_failed_sitting(self._original_target_period, self._original_target_year)
            self._set_hint(
                self.failed_hint,
                (
                    "Filled automatically from the ended target sitting "
                    f"({format_sitting(self._original_target_period, self._original_target_year)})."
                ),
            )
        self._suggest_retake_fields()
        self._sync_status_fields(COURSE_STATUS_RETAKE)

    def _rebuild_retake_buttons(self) -> None:
        layout = self.retake_suggest_row.layout()
        for button in self._retake_buttons:
            layout.removeWidget(button)
            button.deleteLater()
        self._retake_buttons = []
        failed = self._current_failed_sitting()
        options = retake_targets(failed[0], failed[1]) if failed else []
        self.retake_suggest_row.setVisible(bool(options) and is_course_retake(self.status_combo.currentText()))
        if not options:
            return
        stretch_index = layout.count() - 1
        for period, year in options:
            button = secondary_button(format_sitting(period, year))
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.clicked.connect(
                lambda _=False, p=period, y=year: self._choose_retake_target(p, y)
            )
            layout.insertWidget(stretch_index, button)
            stretch_index += 1
            self._retake_buttons.append(button)

    def _choose_retake_target(self, period: str, year: int) -> None:
        self._target_manual = True
        self._set_target_sitting(period, year)
        self._set_hint(
            self.target_hint,
            f"Target set to {format_sitting(period, year)} from the retake rule.",
        )
        self._refresh_issues()

    def _on_failed_period_changed(self, period: str) -> None:
        self._sync_failed_year(period)
        if self._loading or self._applying:
            return
        self._failed_manual = True
        self._set_hint(self.failed_hint, "")
        if is_course_retake(self.status_combo.currentText()) and not self._target_manual:
            self._suggest_retake_fields()
        else:
            self._rebuild_retake_buttons()
        self._refresh_hints()
        self._refresh_issues()

    def _on_failed_year_changed(self, _value: int) -> None:
        if self._loading or self._applying:
            return
        self._failed_manual = True
        if is_course_retake(self.status_combo.currentText()) and not self._target_manual:
            self._suggest_retake_fields()
        else:
            self._rebuild_retake_buttons()
        self._refresh_issues()

    def _on_target_period_changed(self, period: str) -> None:
        self._sync_target_year(period)
        if not self._loading and not self._applying:
            self._target_manual = True
            self._set_hint(self.target_hint, "")
            self._refresh_issues()

    def _on_target_year_changed(self, _value: int) -> None:
        if not self._loading and not self._applying:
            self._target_manual = True
            self._set_hint(self.target_hint, "")
            self._refresh_issues()

    def _draft_course(self) -> Course:
        payload = self.values()
        return Course(
            id=0,
            name=payload["name"] or "Course",
            color_hex=payload["color"],
            status=payload["status"],
            created_at="",
            passed_period=payload["passed_period"],
            passed_year=payload["passed_year"],
            passed_date=payload["passed_date"],
            target_period=payload["target_period"],
            target_year=payload["target_year"],
            failed_period=payload["failed_period"],
            failed_year=payload["failed_year"],
            semester=payload["semester"],
        )

    def _refresh_hints(self) -> None:
        status = self.status_combo.currentText()
        if is_course_passed(status):
            previous = format_sitting(self._original_target_period, self._original_target_year)
            if previous:
                self._set_hint(
                    self.passed_clear_hint,
                    f"The previous target sitting {previous} will be cleared when this course is saved as passed.",
                )
            else:
                self._set_hint(self.passed_clear_hint, "")
        else:
            self._set_hint(self.passed_clear_hint, "")
        if is_course_retake(status):
            self._rebuild_retake_buttons()

    def _refresh_issues(self) -> None:
        if self._loading:
            return
        issues = course_issues(self._draft_course(), self._today)
        # While recording a pass, the previous target is expected to disappear on save.
        if is_course_passed(self.status_combo.currentText()):
            issues = [issue for issue in issues if issue.code == "passed_date_mismatch"]
        issue = issues[0] if issues else None
        self._active_issue = issue
        if issue is None:
            self._set_hint(self.issue_label, "")
            self.issue_action.setVisible(False)
            self.issue_actions_host.setVisible(False)
            return
        self._set_hint(self.issue_label, issue.message)
        if issue.action_label:
            self.issue_action.setText(issue.action_label)
            self.issue_action.setVisible(True)
            self.issue_actions_host.setVisible(True)
        else:
            self.issue_action.setVisible(False)
            self.issue_actions_host.setVisible(False)

    def _apply_issue_suggestion(self) -> None:
        issue = self._active_issue
        if issue is None:
            return
        if issue.suggested_status:
            previous = self._applying
            self._applying = True
            self.status_combo.setCurrentText(issue.suggested_status)
            self._applying = previous
            self._sync_status_fields(issue.suggested_status)
        if issue.suggested_failed_period and issue.suggested_failed_year is not None:
            self._failed_manual = False
            self._set_failed_sitting(issue.suggested_failed_period, issue.suggested_failed_year)
        if issue.suggested_target_period and issue.suggested_target_year is not None:
            self._target_manual = False
            self._set_target_sitting(issue.suggested_target_period, issue.suggested_target_year)
        if issue.suggested_passed_period and issue.suggested_passed_year is not None:
            self._passed_manual = False
            self._set_passed_sitting(issue.suggested_passed_period, issue.suggested_passed_year)
        if is_course_retake(self.status_combo.currentText()):
            self._suggest_retake_fields()
        self._refresh_hints()
        self._refresh_issues()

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
                payload["passed_date"] = _iso_from_qdate(self.passed_date_edit.date())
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
        today: date | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.session = session
        self._today = today or date.today()
        self._loading = True
        self._applying = False
        self._period_manual = session is not None
        self.setWindowTitle("Edit session" if session else "Log Study")
        self.setModal(True)
        self.setMinimumSize(320, 280)
        self.resize(560, 540)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        heading = QLabel("Edit session" if session else "Log Study")
        heading.setObjectName("SectionTitle")
        layout.addWidget(heading)
        intro = muted_label("Times are entered in half-hour steps. Backdated entries are allowed.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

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

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")
        self.date_edit.setMaximumDate(QDate.currentDate().addYears(1))
        self.date_edit.setMinimumDate(QDate(1990, 1, 1))
        form.addRow("Date", self.date_edit)

        period_row = QHBoxLayout()
        self.period_combo = QComboBox()
        self.period_combo.addItems(EXAM_PERIODS)
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1990, 2100)
        period_row.addWidget(self.period_combo, 1)
        period_row.addWidget(self.year_spin)
        form.addRow("Period / Year", period_row)
        self.period_hint = _hint_label()
        form.addRow("", self.period_hint)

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

        diff_host = QWidget()
        diff_row = QGridLayout(diff_host)
        diff_row.setContentsMargins(0, 0, 0, 0)
        diff_row.setHorizontalSpacing(6)
        diff_row.setVerticalSpacing(6)
        self.diff_group = QButtonGroup(self)
        self.diff_group.setExclusive(True)
        self._diff_buttons: dict[int, QPushButton] = {}
        for index, (value, label) in enumerate(DIFFICULTY_LABELS.items()):
            button = QPushButton(label)
            button.setObjectName("DifficultyButton")
            button.setCheckable(True)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self.diff_group.addButton(button, value)
            diff_row.addWidget(button, index // 2, index % 2)
            self._diff_buttons[value] = button
        form.addRow("Difficulty", diff_host)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText(
            "e.g. Ch. 4 — Heat transfer coefficients, problems 1–5"
        )
        self.notes_edit.setFixedHeight(110)
        form.addRow("Notes", self.notes_edit)
        layout.addLayout(form)
        layout.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(12, 8, 12, 12)
        buttons.addStretch()
        cancel = secondary_button("Cancel")
        save = primary_button("Save")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        outer.addLayout(buttons)

        self._apply_presets(session, preset_date, preset_period, preset_year)
        self.course_combo.currentIndexChanged.connect(self._on_course_changed)
        self.date_edit.dateChanged.connect(self._on_date_changed)
        self.period_combo.currentTextChanged.connect(self._on_period_changed)
        self.year_spin.valueChanged.connect(self._on_year_changed)
        self._loading = False
        if session is None and not self._period_manual:
            self._apply_inferred_sitting()
        else:
            self._refresh_period_hint()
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

        if preset_date:
            self.date_edit.setDate(QDate.fromString(preset_date, "yyyy-MM-dd"))
        else:
            self.date_edit.setDate(QDate(self._today.year, self._today.month, self._today.day))
        period = normalize_exam_period(preset_period) if preset_period else None
        if period in EXAM_PERIODS and preset_year is not None:
            self.period_combo.setCurrentText(period)
            self.year_spin.setValue(int(preset_year))
            self._period_manual = True
        else:
            inferred_period, inferred_year = period_for_date(self._study_date())
            self.period_combo.setCurrentText(inferred_period)
            self.year_spin.setValue(inferred_year)
        self.start_combo.setCurrentText("09:00")
        self.end_combo.setCurrentText("11:00")
        self._diff_buttons[2].setChecked(True)

    def _selected_course(self) -> Course | None:
        course_id = self.course_combo.currentData()
        if course_id is None:
            return None
        return self.db.get_course(int(course_id))

    def _inferred_sitting(self) -> tuple[str, int, str]:
        period, year = period_for_date(self._study_date())
        return period, year, "the study date"

    def _apply_inferred_sitting(self) -> None:
        period, year, _source = self._inferred_sitting()
        self._applying = True
        self.period_combo.setCurrentText(period)
        self.year_spin.setValue(year)
        self._applying = False
        self._period_manual = False
        self._refresh_period_hint()

    def _refresh_period_hint(self) -> None:
        period, year, source = self._inferred_sitting()
        current = (self.period_combo.currentText(), int(self.year_spin.value()))
        inferred = (period, year)
        date_period, date_year = period_for_date(self._study_date())
        if not self._period_manual and current == inferred:
            text = f"Filled automatically from {source} ({format_sitting(period, year)})."
        elif current != inferred:
            text = (
                f"Suggested sitting from {source}: {format_sitting(period, year)}. "
                "You can keep the value you chose."
            )
        else:
            text = ""
        course = self._selected_course()
        if (
            course is not None
            and not is_course_passed(course.status)
            and course.target_period
            and course.target_year is not None
            and (course.target_period, int(course.target_year)) != (date_period, date_year)
        ):
            extra = (
                f" The course target sitting is "
                f"{format_sitting(course.target_period, course.target_year)}."
            )
            text = (text + extra).strip()
        self.period_hint.setText(text)
        self.period_hint.setVisible(bool(text))

    def _on_course_changed(self, _index: int) -> None:
        if self._loading or self._applying:
            return
        if not self._period_manual:
            self._apply_inferred_sitting()
        else:
            self._refresh_period_hint()

    def _on_date_changed(self, _qdate: QDate) -> None:
        if self._loading or self._applying:
            return
        if not self._period_manual:
            self._apply_inferred_sitting()
        else:
            self._refresh_period_hint()

    def _on_period_changed(self, _period: str) -> None:
        if self._loading or self._applying:
            return
        self._period_manual = True
        self._refresh_period_hint()

    def _on_year_changed(self, _year: int) -> None:
        if self._loading or self._applying:
            return
        self._period_manual = True
        self._refresh_period_hint()

    def _create_course(self) -> None:
        used = [course.color_hex for course in self.db.list_courses()]
        dialog = CourseDialog(self, used_colors=used, today=self._today)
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
        return _iso_from_qdate(self.date_edit.date())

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
