"""GitHub-style contribution heatmap with per-course colour splits."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QWidget

from studytracker.constants import (
    COLOR_BORDER,
    COLOR_EFFORT_RAMP,
    COLOR_EMPTY_CELL,
    COLOR_PANEL,
    COLOR_PARCHMENT,
    COLOR_TEXT,
    COLOR_TEXT_MUTED,
    MONTH_LABELS_SHORT,
    WEEKDAY_LABELS_SHORT,
)
from studytracker.effort import shade_opacity
from studytracker.models import DaySummary
from studytracker.timeutil import format_decimal, format_table_date
from studytracker.ui.theme import academic_font, mix_with_background
from studytracker.ui.widgets import ColorSwatch, FlowLayout, format_hours


class ContributionHeatmap(QWidget):
    dayClicked = Signal(str)
    dayHovered = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._year = date.today().year
        self._range_start = date(self._year, 1, 1)
        self._range_end = date(self._year, 12, 31)
        self._summaries: dict[str, DaySummary] = {}
        self._selected: str | None = None
        self._hover: str | None = None
        self._cell = 16
        self._gap = 3
        self._left = 32
        self._top = 26
        self._cells: dict[str, QRectF] = {}
        self.setMouseTracking(True)
        self.setMinimumWidth(240)
        self.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)
        self._apply_fixed_height()

    def set_year(self, year: int) -> None:
        self.set_range(date(int(year), 1, 1), date(int(year), 12, 31))

    def set_range(self, start: date, end: date) -> None:
        self._range_start = start
        self._range_end = end
        self._year = start.year
        self._rebuild_geometry()
        weeks = self._week_count()
        self.setMinimumWidth(self._left + weeks * 14 + 16)
        self.update()

    def set_summaries(self, summaries: dict[str, DaySummary]) -> None:
        self._summaries = summaries
        self.update()

    def set_selected(self, study_date: str | None) -> None:
        self._selected = study_date
        self.update()

    def year(self) -> int:
        return self._year

    def sizeHint(self) -> QSize:
        weeks = self._week_count()
        width = self._left + weeks * (self._cell + self._gap) + 12
        height = self._top + 7 * (self._cell + self._gap) + 10
        return QSize(width, height)

    def _week_count(self) -> int:
        start = self._grid_start()
        end = self._range_end
        return ((end - start).days // 7) + 1

    def _grid_start(self) -> date:
        return self._range_start - timedelta(days=self._range_start.weekday())

    def _apply_fixed_height(self) -> None:
        needed_h = self._top + 7 * (self._cell + self._gap) + 10
        if self.height() != needed_h or self.minimumHeight() != needed_h:
            self.setFixedHeight(needed_h)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._rebuild_geometry()

    def _rebuild_geometry(self) -> None:
        self._cells.clear()
        start = self._grid_start()
        weeks = self._week_count()
        available_w = max(self.width() - self._left - 16, weeks * 14)
        step_w = available_w / max(weeks, 1)
        step = max(14, min(22, step_w))
        self._cell = max(11, int(step - self._gap))
        for week in range(weeks):
            for weekday in range(7):
                day = start + timedelta(days=week * 7 + weekday)
                if day < self._range_start or day > self._range_end:
                    continue
                x = self._left + week * (self._cell + self._gap)
                y = self._top + weekday * (self._cell + self._gap)
                self._cells[day.isoformat()] = QRectF(x, y, self._cell, self._cell)
        self._apply_fixed_height()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(COLOR_PANEL))
        if not self._cells:
            self._rebuild_geometry()

        label_font = academic_font(12)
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
                painter.setPen(QPen(QColor(COLOR_PARCHMENT), 1.6))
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
            probe = day if self._range_start <= day <= self._range_end else self._range_start
            if probe.month != last_month and (self._range_start <= day <= self._range_end or week == 0):
                x = self._left + week * (self._cell + self._gap)
                painter.drawText(int(x), 16, MONTH_LABELS_SHORT[probe.month - 1])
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
            painter.setPen(QPen(QColor(COLOR_PANEL), 0.8))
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
            display = format_table_date(iso)
            if summary:
                courses = ", ".join(
                    f"{share.course_name} {format_decimal(share.hours)} h" for share in summary.courses
                )
                tip = (
                    f"{display}\n"
                    f"{format_decimal(summary.hours)} h · effort {format_decimal(summary.effort, 2)}\n"
                    f"{courses}"
                )
            else:
                tip = f"{display}\nNo entry"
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
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        base_color: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._base_color = base_color
        self.setFixedHeight(22)
        self.setMinimumWidth(220 if base_color is None else 160)

    def set_base_color(self, base_color: str | None) -> None:
        self._base_color = base_color
        self.setMinimumWidth(220 if base_color is None else 160)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(academic_font(12))
        painter.setPen(QColor(COLOR_TEXT_MUTED))
        if self._base_color:
            left_label = "Less"
            right_label = "More"
            base = self._base_color
            left_width = 40
        else:
            left_label = "Light"
            right_label = "Intense effort"
            base = COLOR_EFFORT_RAMP
            left_width = 42
        painter.drawText(0, 16, left_label)
        x = left_width
        painter.fillRect(QRectF(x, 5, 12, 12), QColor(COLOR_EMPTY_CELL))
        x += 16
        for level in range(1, 5):
            color = mix_with_background(base, shade_opacity(level), COLOR_EMPTY_CELL)
            painter.fillRect(QRectF(x, 5, 12, 12), color)
            x += 16
        painter.setPen(QColor(COLOR_TEXT_MUTED))
        painter.drawText(x + 4, 16, right_label)
        painter.end()


class CourseLegendItem(QWidget):
    clicked = Signal(int)

    def __init__(
        self,
        course_id: int,
        name: str,
        color_hex: str,
        hours: float,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._course_id = course_id
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"Open course page: {name}")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(6)
        layout.addWidget(ColorSwatch(color_hex, 12))
        name_label = QLabel(name)
        name_label.setObjectName("Muted")
        hours_label = QLabel(format_hours(hours))
        hours_label.setObjectName("Muted")
        layout.addWidget(name_label)
        layout.addWidget(hours_label)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._course_id)
        super().mousePressEvent(event)


class CourseHoursLegend(QWidget):
    courseClicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = FlowLayout(self, margin=0, hspacing=16, vspacing=8)
        self._layout.setContentsMargins(0, 6, 0, 0)
        self.setLayout(self._layout)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._layout.heightForWidth(width)

    def sizeHint(self) -> QSize:  # noqa: N802
        width = self.width() if self.width() > 0 else 640
        return QSize(width, max(self.heightForWidth(width), 22))

    def set_courses(self, rows: list[tuple[int, str, str, float]]) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        for course_id, name, color, hours in rows:
            chip = CourseLegendItem(course_id, name, color, hours)
            chip.clicked.connect(self.courseClicked.emit)
            self._layout.addWidget(chip)
        self.relayout()
        self.updateGeometry()
        QTimer.singleShot(0, self.relayout)

    def relayout(self) -> None:
        rect = self.contentsRect()
        if rect.width() <= 0:
            rect.setWidth(max(self.width(), 320))
            rect.setHeight(max(self.height(), 24))
        self._layout.setGeometry(rect)
        needed = self._layout.heightForWidth(max(rect.width(), 1))
        if needed > 0:
            self.setMinimumHeight(needed)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.relayout()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.relayout()
