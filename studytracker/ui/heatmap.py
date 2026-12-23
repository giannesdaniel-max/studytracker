"""Θερμοχάρτης συνεισφοράς τύπου GitHub με διαχωρισμό χρωμάτων ανά μάθημα."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from studytracker.constants import (
    COLOR_BG,
    COLOR_BORDER,
    COLOR_BRASS,
    COLOR_EMPTY_CELL,
    COLOR_TEXT,
    COLOR_TEXT_MUTED,
    MONTH_LABELS_SHORT,
    WEEKDAY_LABELS_SHORT,
)
from studytracker.effort import shade_opacity
from studytracker.models import DaySummary
from studytracker.ui.theme import academic_font, mix_with_background


class ContributionHeatmap(QWidget):
    dayClicked = Signal(str)
    dayHovered = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._year = date.today().year
        self._summaries: dict[str, DaySummary] = {}
        self._selected: str | None = None
        self._hover: str | None = None
        self._cell = 14
        self._gap = 3
        self._left = 30
        self._top = 24
        self._cells: dict[str, QRectF] = {}
        self.setMouseTracking(True)
        self.setMinimumHeight(168)
        self.setMinimumWidth(780)

    def set_year(self, year: int) -> None:
        self._year = int(year)
        self._rebuild_geometry()
        self.update()

    def set_summaries(self, summaries: dict[str, DaySummary]) -> None:
        self._summaries = summaries
        self.update()

    def set_selected(self, study_date: str | None) -> None:
        self._selected = study_date
        self.update()

    def year(self) -> int:
        return self._year

    def sizeHint(self):
        from PySide6.QtCore import QSize

        weeks = self._week_count()
        width = self._left + weeks * (self._cell + self._gap) + 12
        height = self._top + 7 * (self._cell + self._gap) + 28
        return QSize(width, height)

    def _week_count(self) -> int:
        start = self._grid_start()
        end = date(self._year, 12, 31)
        return ((end - start).days // 7) + 1

    def _grid_start(self) -> date:
        jan1 = date(self._year, 1, 1)
        return jan1 - timedelta(days=jan1.weekday())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._rebuild_geometry()

    def _rebuild_geometry(self) -> None:
        self._cells.clear()
        start = self._grid_start()
        weeks = self._week_count()
        available_w = max(self.width() - self._left - 16, weeks * 10)
        available_h = max(self.height() - self._top - 12, 7 * 12)
        step_w = available_w / max(weeks, 1)
        step_h = available_h / 7
        step = max(12, min(20, min(step_w, step_h)))
        self._cell = max(10, int(step - self._gap))
        for week in range(weeks):
            for weekday in range(7):
                day = start + timedelta(days=week * 7 + weekday)
                if day.year != self._year:
                    continue
                x = self._left + week * (self._cell + self._gap)
                y = self._top + weekday * (self._cell + self._gap)
                self._cells[day.isoformat()] = QRectF(x, y, self._cell, self._cell)
        needed_h = self._top + 7 * (self._cell + self._gap) + 8
        if self.minimumHeight() != needed_h:
            self.setMinimumHeight(needed_h)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(COLOR_BG))
        if not self._cells:
            self._rebuild_geometry()

        label_font = academic_font(9)
        painter.setFont(label_font)
        painter.setPen(QColor(COLOR_TEXT_MUTED))
        for weekday, label in enumerate(WEEKDAY_LABELS_SHORT):
            y = self._top + weekday * (self._cell + self._gap) + self._cell - 2
            painter.drawText(2, int(y), label)

        self._draw_month_labels(painter)

        for iso, rect in self._cells.items():
            summary = self._summaries.get(iso)
            self._paint_cell(painter, rect, summary)
            if iso == self._selected:
                painter.setPen(QPen(QColor(COLOR_BRASS), 1.6))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect.adjusted(-1.2, -1.2, 1.2, 1.2), 3, 3)
            elif iso == self._hover:
                painter.setPen(QPen(QColor(COLOR_TEXT), 1.0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect.adjusted(-0.8, -0.8, 0.8, 0.8), 3, 3)

        painter.end()

    def _draw_month_labels(self, painter: QPainter) -> None:
        painter.setPen(QColor(COLOR_TEXT_MUTED))
        last_month = None
        start = self._grid_start()
        weeks = self._week_count()
        for week in range(weeks):
            day = start + timedelta(days=week * 7)
            # Χρησιμοποίησε την πρώτη ημέρα της εβδομάδας που ανήκει στο έτος.
            probe = day if day.year == self._year else date(self._year, 1, 1)
            if probe.month != last_month and (day.year == self._year or week == 0):
                x = self._left + week * (self._cell + self._gap)
                painter.drawText(int(x), 14, MONTH_LABELS_SHORT[probe.month - 1])
                last_month = probe.month

    def _paint_cell(self, painter: QPainter, rect: QRectF, summary: DaySummary | None) -> None:
        path = QPainterPath()
        path.addRoundedRect(rect, 2.4, 2.4)
        painter.setClipPath(path)
        if summary is None or summary.shade <= 0 or not summary.courses:
            painter.fillPath(path, QColor(COLOR_EMPTY_CELL))
            painter.setClipping(False)
            painter.setPen(QPen(QColor(COLOR_BORDER), 0.6))
            painter.drawPath(path)
            return

        opacity = shade_opacity(summary.shade)
        courses = summary.courses
        if len(courses) == 1:
            color = mix_with_background(courses[0].color_hex, opacity, COLOR_EMPTY_CELL)
            painter.fillPath(path, color)
        else:
            total = sum(max(share.hours, 0.01) for share in courses) or 1.0
            x = rect.left()
            for index, share in enumerate(courses):
                width = rect.width() * (max(share.hours, 0.01) / total)
                if index == len(courses) - 1:
                    width = rect.right() - x
                band = QRectF(x, rect.top(), width + 0.4, rect.height())
                painter.fillRect(band, mix_with_background(share.color_hex, opacity, COLOR_EMPTY_CELL))
                x += width
            # Διαγώνια γραμμή διαχωρισμού για ευκρινή ανάγνωση πολλαπλών μαθημάτων.
            painter.setPen(QPen(QColor(COLOR_BG), 0.8))
            painter.drawLine(rect.topLeft(), rect.bottomRight())
        painter.setClipping(False)
        painter.setPen(QPen(QColor(COLOR_BORDER), 0.5))
        painter.drawPath(path)

    def _date_at(self, pos) -> str | None:
        point = pos.toPointF() if hasattr(pos, "toPointF") else pos
        for iso, rect in self._cells.items():
            if rect.adjusted(-1, -1, 1, 1).contains(point):
                return iso
        return None

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        iso = self._date_at(event.position())
        if iso != self._hover:
            self._hover = iso
            self.update()
        if iso:
            summary = self._summaries.get(iso)
            if summary:
                courses = ", ".join(
                    f"{share.course_name} {share.hours:.1f}ω" for share in summary.courses
                )
                tip = (
                    f"{iso}\n"
                    f"{summary.hours:.1f} ώρες · προσπάθεια {summary.effort:.2f}\n"
                    f"{courses}"
                )
            else:
                tip = f"{iso}\nΚαμία καταχώριση"
            self.setToolTip(tip)
            self.dayHovered.emit(iso)
        else:
            self.setToolTip("")
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = None
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            iso = self._date_at(event.position())
            if iso:
                self._selected = iso
                self.dayClicked.emit(iso)
                self.update()
        super().mousePressEvent(event)


class HeatmapLegend(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(22)
        self.setMinimumWidth(220)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(academic_font(9))
        painter.setPen(QColor(COLOR_TEXT_MUTED))
        painter.drawText(0, 15, "Λιγότερο")
        x = 68
        painter.fillRect(QRectF(x, 4, 12, 12), QColor(COLOR_EMPTY_CELL))
        x += 16
        base = "#3D7A5E"
        for level in range(1, 5):
            color = mix_with_background(base, shade_opacity(level), COLOR_EMPTY_CELL)
            painter.fillRect(QRectF(x, 4, 12, 12), color)
            x += 16
        painter.setPen(QColor(COLOR_TEXT_MUTED))
        painter.drawText(x + 4, 15, "Περισσότερο")
        painter.end()
