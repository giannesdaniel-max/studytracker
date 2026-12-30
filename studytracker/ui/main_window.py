"""Main StudyTracker window."""

from __future__ import annotations

from PySide6.QtCore import QSettings, QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import (
    NAV_COURSES,
    NAV_DATA,
    NAV_OVERVIEW,
    NAV_PLAN,
    NAV_REWARDS,
)
from studytracker.database import Database, DatabaseError
from studytracker.icons import load_app_icon
from studytracker.rewards import evaluate_rewards
from studytracker.ui.courses import CourseDetailScreen, CoursesScreen
from studytracker.ui.data_view import DataScreen
from studytracker.ui.dialogs import SessionDialog
from studytracker.ui.overview import OverviewScreen
from studytracker.ui.plan_view import PlanScreen
from studytracker.ui.rewards_view import RewardsScreen
from studytracker.ui.theme import academic_font

NARROW_WINDOW = 860
SIDEBAR_WIDE = 200
SIDEBAR_NARROW = 0


class MainWindow(QMainWindow):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.setWindowTitle("StudyTracker")
        icon = load_app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.resize(1380, 900)
        self.setMinimumSize(640, 480)
        self.setFont(academic_font(12))
        self._settings = QSettings("StudyTracker", "StudyTracker")
        self._restore_geometry()

        root = QWidget()
        root.setObjectName("Root")
        self._root_layout = QHBoxLayout(root)
        self._root_layout.setContentsMargins(0, 0, 0, 0)
        self._root_layout.setSpacing(0)

        self.sidebar = QWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(SIDEBAR_WIDE)
        side_layout = QVBoxLayout(self.sidebar)
        side_layout.setContentsMargins(16, 20, 16, 16)
        side_layout.setSpacing(8)
        title = QLabel("StudyTracker")
        title.setObjectName("AppTitle")
        title.setWordWrap(True)
        subtitle = QLabel("Academic study ledger")
        subtitle.setObjectName("AppSubtitle")
        subtitle.setWordWrap(True)
        side_layout.addWidget(title)
        side_layout.addWidget(subtitle)
        side_layout.addSpacing(18)

        self._nav_buttons: dict[str, QPushButton] = {}
        for key in (NAV_OVERVIEW, NAV_COURSES, NAV_PLAN, NAV_REWARDS, NAV_DATA):
            button = QPushButton(key)
            button.setObjectName("NavButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, name=key: self.show_page(name))
            side_layout.addWidget(button)
            self._nav_buttons[key] = button
        side_layout.addStretch()
        footer = QLabel("StudyTracker · v0.2")
        footer.setObjectName("LedgerMark")
        footer.setWordWrap(True)
        side_layout.addWidget(footer)
        self._root_layout.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        self.top_nav = QWidget()
        self.top_nav.setObjectName("Sidebar")
        top_layout = QHBoxLayout(self.top_nav)
        top_layout.setContentsMargins(8, 8, 8, 8)
        top_layout.setSpacing(4)
        self._top_nav_buttons: dict[str, QPushButton] = {}
        for key in (NAV_OVERVIEW, NAV_COURSES, NAV_PLAN, NAV_REWARDS, NAV_DATA):
            button = QPushButton(key)
            button.setObjectName("NavButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)
            button.setMinimumWidth(64)
            button.clicked.connect(lambda _=False, name=key: self.show_page(name))
            top_layout.addWidget(button)
            self._top_nav_buttons[key] = button
        self.top_nav.setVisible(False)
        right.addWidget(self.top_nav)

        self.banner = QLabel("")
        self.banner.setObjectName("Banner")
        self.banner.setVisible(False)
        self.banner.setWordWrap(True)
        right.addWidget(self.banner)

        self.stack = QStackedWidget()
        self.overview = OverviewScreen(db)
        self.courses = CoursesScreen(db)
        self.plan = PlanScreen(db)
        self.course_detail = CourseDetailScreen(db)
        self.rewards = RewardsScreen(db)
        self.data = DataScreen(db)
        self._course_origin = NAV_COURSES
        self.data.set_changed_callback(self.refresh_all)
        self.data.set_status_callback(self.show_status)

        self.stack.addWidget(self.overview)
        self.stack.addWidget(self.courses)
        self.stack.addWidget(self.plan)
        self.stack.addWidget(self.course_detail)
        self.stack.addWidget(self.rewards)
        self.stack.addWidget(self.data)
        right.addWidget(self.stack, 1)

        right_host = QWidget()
        right_host.setLayout(right)
        self._root_layout.addWidget(right_host, 1)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Ready")

        self.overview.addSessionRequested.connect(self.open_session_dialog)
        self.overview.addToDayRequested.connect(self.open_session_dialog_for_day)
        self.overview.editSessionRequested.connect(self.edit_session)
        self.overview.deleteSessionRequested.connect(self.delete_session)
        self.overview.filtersChanged.connect(self._sync_course_filters)
        self.overview.courseOpened.connect(self.open_course)
        self.overview.rewardsRequested.connect(lambda: self.show_page(NAV_REWARDS))
        self.courses.courseOpened.connect(lambda cid: self.open_course(cid, NAV_COURSES))
        self.courses.coursesChanged.connect(self.refresh_all)
        self.plan.courseOpened.connect(lambda cid: self.open_course(cid, NAV_PLAN))
        self.plan.coursesChanged.connect(self.refresh_all)
        self.course_detail.backRequested.connect(self._leave_course_detail)
        self.course_detail.addSessionRequested.connect(self.open_session_dialog_for_course)
        self.course_detail.editSessionRequested.connect(self.edit_session)
        self.course_detail.deleteSessionRequested.connect(self.delete_session)
        self.course_detail.courseChanged.connect(self.refresh_all)

        self._banner_timer = QTimer(self)
        self._banner_timer.setSingleShot(True)
        self._banner_timer.timeout.connect(lambda: self.banner.setVisible(False))

        self._install_shortcuts()
        evaluate_rewards(self.db, persist=True)
        self.show_page(NAV_OVERVIEW)
        self._apply_chrome()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._apply_chrome()

    def _apply_chrome(self) -> None:
        narrow = self.width() < NARROW_WINDOW
        self.sidebar.setVisible(not narrow)
        self.top_nav.setVisible(narrow)
        if not narrow:
            self.sidebar.setFixedWidth(SIDEBAR_WIDE)

    def _restore_geometry(self) -> None:
        geometry = self._settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)

    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.open_session_dialog)
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self.show_page(NAV_OVERVIEW))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self.show_page(NAV_COURSES))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self.show_page(NAV_PLAN))
        QShortcut(QKeySequence("Ctrl+4"), self, activated=lambda: self.show_page(NAV_REWARDS))
        QShortcut(QKeySequence("Ctrl+5"), self, activated=lambda: self.show_page(NAV_DATA))

    def show_status(self, text: str) -> None:
        self.statusBar().showMessage(text, 6000)

    def _set_nav_active(self, name: str) -> None:
        for mapping in (self._nav_buttons, self._top_nav_buttons):
            for key, button in mapping.items():
                button.setProperty("active", "true" if key == name else "false")
                button.style().unpolish(button)
                button.style().polish(button)

    def show_page(self, name: str) -> None:
        mapping = {
            NAV_OVERVIEW: self.overview,
            NAV_COURSES: self.courses,
            NAV_PLAN: self.plan,
            NAV_REWARDS: self.rewards,
            NAV_DATA: self.data,
        }
        widget = mapping.get(name, self.overview)
        if name == NAV_COURSES:
            self._sync_course_filters()
        if name == NAV_PLAN:
            self.plan.refresh()
        if name == NAV_DATA:
            self.data.refresh()
        if name == NAV_OVERVIEW:
            self.overview.refresh()
        self.stack.setCurrentWidget(widget)
        if name == NAV_REWARDS:
            self.rewards.refresh()
        self._set_nav_active(name)

    def open_course(self, course_id: int, origin: str | None = None) -> None:
        if origin:
            self._course_origin = origin
        elif self.stack.currentWidget() is self.plan:
            self._course_origin = NAV_PLAN
        elif self.stack.currentWidget() is not self.course_detail:
            self._course_origin = NAV_COURSES
        self.course_detail.show_course(course_id, self.overview.current_year())
        self.stack.setCurrentWidget(self.course_detail)
        highlight = NAV_PLAN if self._course_origin == NAV_PLAN else NAV_COURSES
        self._set_nav_active(highlight)

    def _leave_course_detail(self) -> None:
        self.show_page(self._course_origin if self._course_origin in (NAV_COURSES, NAV_PLAN) else NAV_COURSES)

    def _sync_course_filters(self) -> None:
        self.courses.set_context(self.overview.current_period(), self.overview.current_exam_year())

    def refresh_all(self) -> None:
        self.overview.refresh()
        self._sync_course_filters()
        self.plan.refresh()
        if self.stack.currentWidget() is self.course_detail and self.course_detail.course_id:
            self.course_detail.refresh()
        self.rewards.refresh()

    def open_session_dialog(self) -> None:
        self._run_session_dialog()

    def open_session_dialog_for_day(self, study_date: str) -> None:
        self._run_session_dialog(preset_date=study_date)

    def open_session_dialog_for_course(self, course_id: int) -> None:
        self._run_session_dialog(preset_course_id=course_id)

    def edit_session(self, session_id: int) -> None:
        session = self.db.get_session(session_id)
        if session is None:
            return
        self._run_session_dialog(session=session)

    def delete_session(self, session_id: int) -> None:
        answer = QMessageBox.question(
            self,
            "Delete session",
            "Delete the selected study session?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete_session(session_id)
        except DatabaseError as exc:
            QMessageBox.warning(self, "Delete", str(exc))
            return
        evaluate_rewards(self.db, persist=True)
        self.refresh_all()
        self.show_status("Session deleted.")

    def _run_session_dialog(
        self,
        *,
        session=None,
        preset_course_id: int | None = None,
        preset_date: str | None = None,
    ) -> None:
        dialog = SessionDialog(
            self.db,
            self,
            session=session,
            preset_course_id=preset_course_id,
            preset_date=preset_date,
        )
        if dialog.exec() != dialog.DialogCode.Accepted:
            self.refresh_all()
            return
        payload = dialog.payload()
        try:
            if session is None:
                self.db.add_session(**payload)
            else:
                self.db.update_session(session.id, **payload)
        except (DatabaseError, ValueError) as exc:
            QMessageBox.warning(self, "Log Study", str(exc))
            return
        _, newly = evaluate_rewards(self.db, persist=True)
        self.refresh_all()
        self.show_status("Session updated." if session else "Session saved.")
        if newly:
            titles = " · ".join(item.title for item in newly)
            self.show_banner(f"New distinction: {titles}")

    def show_banner(self, text: str) -> None:
        self.banner.setText(text)
        self.banner.setVisible(True)
        self._banner_timer.start(7000)
