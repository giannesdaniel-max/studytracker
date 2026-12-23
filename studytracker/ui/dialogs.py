"""Διάλογοι καταχώρισης συνεδρίας και μαθήματος."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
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

from studytracker.constants import COURSE_PALETTE, COURSE_STATUSES, DIFFICULTY_LABELS, EXAM_PERIODS
from studytracker.database import Database, DatabaseError
from studytracker.models import Session
from studytracker.timeutil import HALF_HOUR_TIMES, TimeValidationError, duration_hours
from studytracker.ui.widgets import muted_label, primary_button, secondary_button


class CourseDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, *, title: str = "Νέο μάθημα") -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.resize(420, 240)
        self._color = COURSE_PALETTE[0][1]

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("π.χ. Φαινόμενα Μεταφοράς 2")
        self.status_combo = QComboBox()
        self.status_combo.addItems(COURSE_STATUSES)
        form.addRow("Όνομα", self.name_edit)
        form.addRow("Κατάσταση", self.status_combo)
        layout.addLayout(form)

        layout.addWidget(muted_label("Χρώμα μαθήματος"))
        colors = QHBoxLayout()
        self._color_buttons: list[QPushButton] = []
        for name, hex_color in COURSE_PALETTE:
            button = QPushButton()
            button.setFixedSize(28, 28)
            button.setToolTip(name)
            button.setCheckable(True)
            button.setStyleSheet(
                f"background-color: {hex_color}; border: 1px solid #2A2F3A; border-radius: 3px;"
            )
            button.clicked.connect(lambda _=False, c=hex_color, b=button: self._pick_color(c, b))
            colors.addWidget(button)
            self._color_buttons.append(button)
        colors.addStretch()
        layout.addLayout(colors)
        self._color_buttons[0].setChecked(True)
        self._color_buttons[0].setStyleSheet(
            f"background-color: {self._color}; border: 2px solid #B8924A; border-radius: 3px;"
        )

        buttons = QDialogButtonBox()
        save = primary_button("Αποθήκευση")
        cancel = secondary_button("Ακύρωση")
        buttons.addButton(save, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(cancel, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self, color: str, chosen: QPushButton) -> None:
        self._color = color
        for button, (_, hex_color) in zip(self._color_buttons, COURSE_PALETTE):
            border = "#B8924A" if button is chosen else "#2A2F3A"
            width = 2 if button is chosen else 1
            button.setChecked(button is chosen)
            button.setStyleSheet(
                f"background-color: {hex_color}; border: {width}px solid {border}; border-radius: 3px;"
            )

    def values(self) -> tuple[str, str, str]:
        return self.name_edit.text().strip(), self._color, self.status_combo.currentText()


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
        self.setWindowTitle("Επεξεργασία συνεδρίας" if session else "Καταχώριση Διαβάσματος")
        self.setModal(True)
        self.resize(520, 560)

        layout = QVBoxLayout(self)
        heading = QLabel("Επεξεργασία συνεδρίας" if session else "Καταχώριση Διαβάσματος")
        heading.setObjectName("SectionTitle")
        layout.addWidget(heading)
        layout.addWidget(muted_label("Οι ώρες καταχωρίζονται σε βήματα μισής ώρας. Επιτρέπεται αναδρομική ημερομηνία."))

        form = QFormLayout()
        course_row = QHBoxLayout()
        self.course_combo = QComboBox()
        self._reload_courses(preset_course_id or (session.course_id if session else None))
        new_course = secondary_button("+ Νέο μάθημα")
        new_course.clicked.connect(self._create_course)
        course_row.addWidget(self.course_combo, 1)
        course_row.addWidget(new_course)
        form.addRow("Μάθημα", course_row)

        period_row = QHBoxLayout()
        self.period_combo = QComboBox()
        self.period_combo.addItems(EXAM_PERIODS)
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1990, 2100)
        period_row.addWidget(self.period_combo, 1)
        period_row.addWidget(self.year_spin)
        form.addRow("Εξεταστική / Έτος", period_row)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")
        self.date_edit.setMaximumDate(QDate.currentDate().addYears(1))
        self.date_edit.setMinimumDate(QDate(1990, 1, 1))
        form.addRow("Ημερομηνία", self.date_edit)

        time_row = QHBoxLayout()
        self.start_combo = QComboBox()
        self.end_combo = QComboBox()
        self.start_combo.addItems(HALF_HOUR_TIMES)
        self.end_combo.addItems(HALF_HOUR_TIMES)
        self.start_combo.currentTextChanged.connect(self._refresh_duration)
        self.end_combo.currentTextChanged.connect(self._refresh_duration)
        time_row.addWidget(QLabel("Έναρξη"))
        time_row.addWidget(self.start_combo)
        time_row.addWidget(QLabel("Λήξη"))
        time_row.addWidget(self.end_combo)
        form.addRow("Ώρες", time_row)

        self.duration_label = QLabel("Διάρκεια: —")
        self.duration_label.setObjectName("Muted")
        form.addRow("", self.duration_label)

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
        form.addRow("Δυσκολία", diff_row)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Τι διάβασα")
        self.notes_edit.setFixedHeight(110)
        form.addRow("Τι διάβασα", self.notes_edit)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = secondary_button("Ακύρωση")
        save = primary_button("Αποθήκευση")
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
            self.period_combo.setCurrentText(session.exam_period)
            self.year_spin.setValue(session.exam_year)
            qdate = QDate.fromString(session.study_date, "yyyy-MM-dd")
            self.date_edit.setDate(qdate)
            self.start_combo.setCurrentText(session.start_time)
            self.end_combo.setCurrentText(session.end_time)
            self._diff_buttons[session.difficulty].setChecked(True)
            self.notes_edit.setPlainText(session.notes)
            return

        period = preset_period if preset_period in EXAM_PERIODS else "Χειμερινή"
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
        dialog = CourseDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name, color, status = dialog.values()
        try:
            course = self.db.add_course(name, color, status)
        except DatabaseError as exc:
            QMessageBox.warning(self, "Μάθημα", str(exc))
            return
        self._reload_courses(course.id)

    def _refresh_duration(self) -> None:
        try:
            hours = duration_hours(self.start_combo.currentText(), self.end_combo.currentText())
            text = f"{hours:.1f}".replace(".", ",")
            self.duration_label.setText(f"Διάρκεια: {text} ώρες")
        except TimeValidationError:
            self.duration_label.setText("Διάρκεια: μη έγκυρο διάστημα")

    def _submit(self) -> None:
        if self.course_combo.currentData() is None:
            QMessageBox.warning(self, "Καταχώριση", "Δημιουργήστε πρώτα ένα μάθημα.")
            return
        if self.diff_group.checkedId() < 1:
            QMessageBox.warning(self, "Καταχώριση", "Επιλέξτε επίπεδο δυσκολίας.")
            return
        try:
            duration_hours(self.start_combo.currentText(), self.end_combo.currentText())
        except TimeValidationError as exc:
            QMessageBox.warning(self, "Καταχώριση", str(exc))
            return
        self.accept()

    def payload(self) -> dict:
        qdate = self.date_edit.date()
        return {
            "course_id": int(self.course_combo.currentData()),
            "exam_period": self.period_combo.currentText(),
            "exam_year": int(self.year_spin.value()),
            "study_date": f"{qdate.year():04d}-{qdate.month():02d}-{qdate.day():02d}",
            "start_time": self.start_combo.currentText(),
            "end_time": self.end_combo.currentText(),
            "difficulty": int(self.diff_group.checkedId()),
            "notes": self.notes_edit.toPlainText().strip(),
        }
