"""Εβδομαδιαίο ραβδόγραμμα ωρών μελέτης."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from studytracker.constants import COLOR_BG, COLOR_BORDER, COLOR_BRASS, COLOR_TEXT, COLOR_TEXT_MUTED, WEEKDAY_LABELS_SHORT
from studytracker.ui.theme import academic_font


class WeeklyBarChart(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bars: list[dict] = []
        self.setMinimumHeight(150)
        self.setMinimumWidth(280)

    def set_bars(self, bars: list[dict]) -> None:
        self._bars = bars
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(COLOR_BG))
        painter.setFont(academic_font(10))

        margin_l, margin_r, margin_t, margin_b = 28, 10, 12, 28
        plot = QRectF(
            margin_l,
            margin_t,
            max(10, self.width() - margin_l - margin_r),
            max(10, self.height() - margin_t - margin_b),
        )
        painter.setPen(QPen(QColor(COLOR_BORDER), 1))
        painter.drawLine(plot.bottomLeft(), plot.bottomRight())

        hours = [float(bar.get("hours") or 0) for bar in self._bars] or [0]
        max_hours = max(max(hours), 1.0)
        count = max(len(self._bars), 1)
        slot = plot.width() / count
        bar_w = min(28.0, slot * 0.55)

        for index, bar in enumerate(self._bars):
            value = float(bar.get("hours") or 0)
            h = (value / max_hours) * (plot.height() - 8)
            x = plot.left() + index * slot + (slot - bar_w) / 2
            y = plot.bottom() - h
            color = QColor(COLOR_BRASS) if value > 0 else QColor(COLOR_BORDER)
            painter.fillRect(QRectF(x, y, bar_w, h), color)
            painter.setPen(QColor(COLOR_TEXT_MUTED))
            label = WEEKDAY_LABELS_SHORT[int(bar.get("weekday", index) % 7)]
            painter.drawText(
                QRectF(plot.left() + index * slot, plot.bottom() + 4, slot, 20),
                Qt.AlignmentFlag.AlignHCenter,
                label,
            )
            if value > 0:
                painter.setPen(QColor(COLOR_TEXT))
                painter.drawText(
                    QRectF(plot.left() + index * slot, y - 16, slot, 16),
                    Qt.AlignmentFlag.AlignHCenter,
                    f"{value:.1f}",
                )

        painter.setPen(QColor(COLOR_TEXT_MUTED))
        painter.drawText(2, int(plot.top() + 10), f"{max_hours:.0f}")
        painter.end()
