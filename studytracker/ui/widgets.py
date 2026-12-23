"""Επαναχρησιμοποιήσιμα στοιχεία διεπαφής."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from studytracker.constants import COLOR_BRASS, COLOR_TEXT_MUTED


def primary_button(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("PrimaryButton")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def secondary_button(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def danger_button(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("DangerButton")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("SectionTitle")
    return label


def muted_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Muted")
    return label


class StatCard(QFrame):
    def __init__(self, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)
        self.value_label = QLabel("0")
        self.value_label.setObjectName("StatValue")
        self.caption = QLabel(label)
        self.caption.setObjectName("StatLabel")
        self.delta = QLabel("")
        self.delta.setObjectName("Muted")
        layout.addWidget(self.caption)
        layout.addWidget(self.value_label)
        layout.addWidget(self.delta)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, value: str, delta: str = "") -> None:
        self.value_label.setText(value)
        self.delta.setText(delta)
        if delta.startswith("+"):
            self.delta.setStyleSheet(f"color: {COLOR_BRASS};")
        elif delta.startswith("−") or delta.startswith("-"):
            self.delta.setStyleSheet("color: #C47A84;")
        else:
            self.delta.setStyleSheet(f"color: {COLOR_TEXT_MUTED};")


class ColorSwatch(QWidget):
    def __init__(self, color_hex: str, size: int = 14, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color_hex
        self.setFixedSize(size, size)

    def set_color(self, color_hex: str) -> None:
        self._color = color_hex
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        from PySide6.QtGui import QColor, QPainter

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(self._color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 2, 2)
        painter.end()


def format_hours(value: float) -> str:
    return f"{value:.1f} ω".replace(".", ",")


def format_change(pct: float | None) -> str:
    if pct is None:
        return "χωρίς προηγούμενη περίοδο"
    sign = "+" if pct > 0 else "−" if pct < 0 else ""
    magnitude = abs(pct)
    return f"{sign}{magnitude:.0f}% έναντι προηγούμενης"
