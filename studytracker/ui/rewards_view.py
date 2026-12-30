"""Academic distinctions screen."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from studytracker.database import Database
from studytracker.rewards import (
    evaluate_rewards,
    format_completion_line,
    format_progress_label,
    format_remaining_label,
    format_repeat_badge,
    next_unearned_rewards,
    progress_ratio,
)
from studytracker.ui.widgets import muted_label, section_title, subsection_title

CATEGORY_SECTIONS = (
    ("Hours", "Hour Milestones"),
    ("Consistency", "Consistency"),
    ("Depth", "Depth & Intensity"),
    ("Courses", "Courses"),
)


class RewardCard(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setMinimumHeight(110)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)
        seal_row = QHBoxLayout()
        seal_row.setContentsMargins(0, 0, 0, 0)
        seal_row.setSpacing(8)
        self.seal = QLabel("SEAL")
        self.seal.setObjectName("RewardSeal")
        self.repeat_badge = QLabel("")
        self.repeat_badge.setObjectName("RewardRepeat")
        seal_row.addWidget(self.seal)
        seal_row.addWidget(self.repeat_badge)
        seal_row.addStretch()
        self.title = QLabel("")
        self.title.setObjectName("RewardTitle")
        self.title.setWordWrap(True)
        self.description = muted_label("")
        self.description.setWordWrap(True)
        self.progress_label = muted_label("")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.completion = QLabel("")
        self.completion.setObjectName("CompletionLine")
        self.completion.setWordWrap(True)
        layout.addLayout(seal_row)
        layout.addWidget(self.title)
        layout.addWidget(self.description)
        layout.addWidget(self.progress_label)
        layout.addWidget(self.bar)
        layout.addWidget(self.completion)

    def apply_state(self, state) -> None:
        self.title.setText(state.title)
        self.description.setText(state.description)
        if state.unlocked:
            self.setProperty("unlocked", "true")
            self.seal.setText("AWARDED")
            self.seal.setProperty("unlocked", "true")
            badge = format_repeat_badge(state)
            self.repeat_badge.setText(badge)
            self.repeat_badge.setVisible(bool(badge))
            self.progress_label.setVisible(False)
            self.bar.setVisible(False)
            self.completion.setVisible(True)
            self.completion.setText(format_completion_line(state))
        else:
            self.setProperty("unlocked", "false")
            self.seal.setText("LOCKED")
            self.seal.setProperty("unlocked", "false")
            self.repeat_badge.setText("")
            self.repeat_badge.setVisible(False)
            self.progress_label.setVisible(True)
            self.progress_label.setText(format_progress_label(state))
            self.bar.setVisible(True)
            self.bar.setValue(int(progress_ratio(state) * 100))
            self.completion.setVisible(False)
            self.completion.setText("")
        self.style().unpolish(self)
        self.style().polish(self)
        self.seal.style().unpolish(self.seal)
        self.seal.style().polish(self.seal)


class RewardsScreen(QWidget):
    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.addWidget(section_title("Rewards"))
        self.summary = muted_label("")
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.host = QWidget()
        self.host_layout = QVBoxLayout(self.host)
        self.host_layout.setContentsMargins(0, 0, 8, 0)
        self.host_layout.setSpacing(10)
        scroll.setWidget(self.host)
        root.addWidget(scroll, 1)
        self._cards: list[RewardCard] = []
        self._columns = 0

    def refresh(self) -> None:
        states, _ = evaluate_rewards(self.db, persist=True)
        unlocked = sum(1 for state in states if state.unlocked)
        self.summary.setText(f"Awarded distinctions: {unlocked} of {len(states)}")
        while self.host_layout.count():
            item = self.host_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._cards.clear()

        grouped: dict[str, list] = {key: [] for key, _ in CATEGORY_SECTIONS}
        for state in states:
            grouped.setdefault(state.category, []).append(state)

        for category, heading in CATEGORY_SECTIONS:
            section_states = grouped.get(category, [])
            if not section_states:
                continue
            self.host_layout.addWidget(subsection_title(heading))
            rule = QFrame()
            rule.setObjectName("SectionRule")
            rule.setFixedHeight(1)
            self.host_layout.addWidget(rule)
            grid_host = QWidget()
            grid = QGridLayout(grid_host)
            grid.setContentsMargins(0, 4, 0, 8)
            grid.setSpacing(12)
            host_width = max(self.width(), 1)
            columns = 1 if host_width < 720 else 3 if host_width >= 1200 else 2
            self._columns = columns
            for col in range(columns):
                grid.setColumnStretch(col, 1)
            for index, state in enumerate(section_states):
                card = RewardCard()
                card.apply_state(state)
                grid.addWidget(card, index // columns, index % columns)
                self._cards.append(card)
            self.host_layout.addWidget(grid_host)
        self.host_layout.addStretch()


class NextRewardsPanel(QFrame):
    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 10)
        root.setSpacing(8)
        root.addWidget(muted_label("Next rewards"))
        self.row = QHBoxLayout()
        self.row.setSpacing(12)
        self._slots: list[tuple[QLabel, QProgressBar, QLabel]] = []
        for _ in range(3):
            host = QWidget()
            box = QVBoxLayout(host)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(4)
            title = QLabel("")
            title.setObjectName("CourseName")
            title.setWordWrap(True)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(10)
            remain = muted_label("")
            box.addWidget(title)
            box.addWidget(bar)
            box.addWidget(remain)
            self.row.addWidget(host, 1)
            self._slots.append((title, bar, remain))
        root.addLayout(self.row)
        self.empty = muted_label("All distinctions awarded.")
        self.empty.setVisible(False)
        root.addWidget(self.empty)
        for child in self.findChildren(QWidget):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_states(self, states) -> None:
        upcoming = next_unearned_rewards(states, 3)
        self.empty.setVisible(not upcoming)
        for index, (title, bar, remain) in enumerate(self._slots):
            host = title.parentWidget()
            if index >= len(upcoming):
                if host is not None:
                    host.setVisible(False)
                continue
            if host is not None:
                host.setVisible(True)
            state = upcoming[index]
            title.setText(state.title)
            bar.setValue(int(progress_ratio(state) * 100))
            remain.setWordWrap(True)
            remain.setText(
                f"{format_progress_label(state).split(' · ')[0]} · {format_remaining_label(state)}"
            )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)
