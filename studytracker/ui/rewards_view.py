"""Οθόνη ακαδημαϊκών διακρίσεων."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from studytracker.constants import COLOR_BRASS, COLOR_LOCKED, COLOR_TEXT, COLOR_TEXT_MUTED
from studytracker.database import Database
from studytracker.rewards import evaluate_rewards, format_progress_label, progress_ratio
from studytracker.ui.widgets import muted_label, section_title


class RewardCard(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)
        self.seal = QLabel("ΣΦΡΑΓΙΔΑ")
        self.seal.setStyleSheet(
            f"color: {COLOR_TEXT_MUTED}; letter-spacing: 2px; font-size: 11px;"
        )
        self.title = QLabel("")
        self.title.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.title.setWordWrap(True)
        self.description = QLabel("")
        self.description.setWordWrap(True)
        self.description.setStyleSheet(f"color: {COLOR_TEXT_MUTED};")
        self.progress_label = muted_label("")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.unlocked_at = muted_label("")
        layout.addWidget(self.seal)
        layout.addWidget(self.title)
        layout.addWidget(self.description)
        layout.addWidget(self.progress_label)
        layout.addWidget(self.bar)
        layout.addWidget(self.unlocked_at)

    def apply_state(self, state) -> None:
        self.title.setText(state.title)
        self.description.setText(state.description)
        self.progress_label.setText(format_progress_label(state))
        self.bar.setValue(int(progress_ratio(state) * 100))
        if state.unlocked:
            self.setStyleSheet(
                f"QFrame#Card {{ background-color: #221E16; border: 1px solid {COLOR_BRASS}; }}"
            )
            self.seal.setText("ΑΠΟΝΕΜΗΘΗΚΕ")
            self.seal.setStyleSheet(
                f"color: {COLOR_BRASS}; letter-spacing: 2px; font-size: 11px; font-weight: 700;"
            )
            self.title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {COLOR_TEXT};")
            stamp = state.unlocked_at or ""
            self.unlocked_at.setText(f"Ημερομηνία απονομής: {stamp}")
        else:
            self.setStyleSheet(
                f"QFrame#Card {{ background-color: #16191F; border: 1px solid {COLOR_LOCKED}; }}"
            )
            self.seal.setText("ΚΛΕΙΣΤΗ ΔΙΑΚΡΙΣΗ")
            self.seal.setStyleSheet(
                f"color: {COLOR_TEXT_MUTED}; letter-spacing: 2px; font-size: 11px;"
            )
            self.unlocked_at.setText("Δεν έχει απονεμηθεί ακόμη.")


class RewardsScreen(QWidget):
    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.addWidget(section_title("Διακρίσεις"))
        root.addWidget(
            muted_label("Ακαδημαϊκές σφραγίδες προόδου. Αποτιμώνται από το σύνολο του αρχείου μελέτης.")
        )
        self.summary = muted_label("")
        root.addWidget(self.summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        self.grid = QGridLayout(host)
        self.grid.setSpacing(12)
        scroll.setWidget(host)
        root.addWidget(scroll, 1)
        self._cards: list[RewardCard] = []

    def refresh(self) -> None:
        states, _ = evaluate_rewards(self.db, persist=True)
        unlocked = sum(1 for state in states if state.unlocked)
        self.summary.setText(f"Απονεμημένες διακρίσεις: {unlocked} από {len(states)}")
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards.clear()
        for index, state in enumerate(states):
            card = RewardCard()
            card.apply_state(state)
            self.grid.addWidget(card, index // 3, index % 3)
            self._cards.append(card)
