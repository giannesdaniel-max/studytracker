"""Weekly study-hour bar chart."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from studytracker.constants import (
    COLOR_BORDER,
    COLOR_CHART_BAR,
    COLOR_PANEL,
    COLOR_TEXT,
    COLOR_TEXT_MUTED,
    WEEKDAY_LABELS_FULL,
    WEEKDAY_LABELS_SHORT,
)
from studytracker.timeutil import format_decimal, format_table_date
from studytracker.ui.theme import academic_font


class WeeklyBarChart(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bars: list[dict] = []
        self._hover_index: int | None = None
        self._bar_rects: list[QRectF] = []
        self.setMinimumHeight(132)
        self.setMaximumHeight(140)
        self.setFixedHeight(136)
        self.setMinimumWidth(280)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)

    def set_bars(self, bars: list[dict]) -> None:
        self._bars = bars
        self.update()

    def _plot_rect(self) -> QRectF:
        margin_l, margin_r, margin_t, margin_b = 36, 12, 16, 28
        return QRectF(
            margin_l,
            margin_t,
            max(10, self.width() - margin_l - margin_r),
            max(10, self.height() - margin_t - margin_b),
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(COLOR_PANEL))
        painter.setFont(academic_font(12))

        plot = self._plot_rect()
        hours = [float(bar.get("hours") or 0) for bar in self._bars] or [0]
        max_hours = max(max(hours), 1.0)
        count = max(len(self._bars), 1)
        slot = plot.width() / count
        bar_w = min(28.0, slot * 0.55)

        painter.setPen(QPen(QColor(COLOR_BORDER), 1))
        for fraction in (0.0, 0.5, 1.0):
            y = plot.bottom() - fraction * (plot.height() - 8)
            painter.drawLine(plot.left(), y, plot.right(), y)

        painter.setPen(QColor(COLOR_TEXT_MUTED))
        painter.drawText(QRectF(0, plot.bottom() - 10, 32, 16), Qt.AlignmentFlag.AlignRight, "0")
        painter.drawText(
            QRectF(0, plot.top() - 2, 32, 16),
            Qt.AlignmentFlag.AlignRight,
            format_decimal(max_hours, 0) if max_hours >= 10 else format_decimal(max_hours),
        )

        self._bar_rects = []
        for index, bar in enumerate(self._bars):
            value = float(bar.get("hours") or 0)
            h = (value / max_hours) * (plot.height() - 8)
            x = plot.left() + index * slot + (slot - bar_w) / 2
            y = plot.bottom() - h
            rect = QRectF(x, y, bar_w, max(h, 0))
            self._bar_rects.append(QRectF(plot.left() + index * slot, plot.top(), slot, plot.height()))
            color = QColor(COLOR_CHART_BAR) if value > 0 else QColor(COLOR_BORDER)
            if index == self._hover_index and value > 0:
                color = QColor("#6E93A3")
            painter.fillRect(rect, color)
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
                    format_decimal(value),
                )

        painter.end()

    def _index_at(self, pos) -> int | None:
        point = pos.toPointF() if hasattr(pos, "toPointF") else pos
        for index, rect in enumerate(self._bar_rects):
            if rect.contains(point):
                return index
        return None

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        index = self._index_at(event.position())
        if index != self._hover_index:
            self._hover_index = index
            self.update()
        if index is not None and 0 <= index < len(self._bars):
            bar = self._bars[index]
            weekday = WEEKDAY_LABELS_FULL[int(bar.get("weekday", index) % 7)]
            date_label = format_table_date(str(bar.get("date")))
            hours = format_decimal(float(bar.get("hours") or 0))
            self.setToolTip(f"{weekday} {date_label}\n{hours} h")
        else:
            self.setToolTip("")
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_index = None
        self.setToolTip("")
        self.update()
        super().leaveEvent(event)
