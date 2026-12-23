"""Κλασικό ακαδημαϊκό σκοτεινό θέμα και τυπογραφία Times New Roman."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from studytracker.constants import (
    COLOR_BG,
    COLOR_BORDER,
    COLOR_BRASS,
    COLOR_BRASS_HOVER,
    COLOR_PANEL,
    COLOR_SECONDARY,
    COLOR_TEXT,
    COLOR_TEXT_MUTED,
    FONT_FAMILIES,
)


def resolve_serif_family() -> str:
    available = set(QFontDatabase.families())
    for family in FONT_FAMILIES:
        if family in available:
            return family
    return "serif"


def academic_font(size: int = 12, bold: bool = False, italic: bool = False) -> QFont:
    font = QFont()
    font.setFamilies(list(FONT_FAMILIES))
    font.setFamily(resolve_serif_family())
    font.setPointSize(size)
    font.setBold(bold)
    font.setItalic(italic)
    font.setStyleHint(QFont.StyleHint.Serif)
    return font


def apply_theme(app: QApplication) -> None:
    family = resolve_serif_family()
    app.setFont(academic_font(12))
    app.setStyle("Fusion")

    palette = QPalette()
    bg = QColor(COLOR_BG)
    panel = QColor(COLOR_PANEL)
    text = QColor(COLOR_TEXT)
    muted = QColor(COLOR_TEXT_MUTED)
    brass = QColor(COLOR_BRASS)
    palette.setColor(QPalette.ColorRole.Window, bg)
    palette.setColor(QPalette.ColorRole.WindowText, text)
    palette.setColor(QPalette.ColorRole.Base, panel)
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(COLOR_SECONDARY))
    palette.setColor(QPalette.ColorRole.Text, text)
    palette.setColor(QPalette.ColorRole.Button, QColor(COLOR_SECONDARY))
    palette.setColor(QPalette.ColorRole.ButtonText, text)
    palette.setColor(QPalette.ColorRole.Highlight, brass)
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(COLOR_BG))
    palette.setColor(QPalette.ColorRole.PlaceholderText, muted)
    palette.setColor(QPalette.ColorRole.ToolTipBase, panel)
    palette.setColor(QPalette.ColorRole.ToolTipText, text)
    app.setPalette(palette)
    app.setStyleSheet(build_stylesheet(family))


def build_stylesheet(family: str) -> str:
    return f"""
    * {{
        font-family: "{family}", "Times New Roman", "Tinos", "Liberation Serif", "DejaVu Serif", serif;
        color: {COLOR_TEXT};
    }}
    QMainWindow, QDialog, QWidget#Root {{
        background-color: {COLOR_BG};
    }}
    QWidget#Sidebar {{
        background-color: {COLOR_PANEL};
        border-right: 1px solid {COLOR_BORDER};
    }}
    QWidget#Panel, QFrame#Panel, QFrame#Card {{
        background-color: {COLOR_PANEL};
        border: 1px solid {COLOR_BORDER};
        border-radius: 4px;
    }}
    QLabel#AppTitle {{
        color: {COLOR_TEXT};
        font-size: 20px;
        font-weight: 700;
        letter-spacing: 0.5px;
    }}
    QLabel#AppSubtitle {{
        color: {COLOR_TEXT_MUTED};
        font-size: 12px;
    }}
    QLabel#SectionTitle {{
        color: {COLOR_TEXT};
        font-size: 18px;
        font-weight: 700;
    }}
    QLabel#Muted {{
        color: {COLOR_TEXT_MUTED};
    }}
    QLabel#StatValue {{
        color: {COLOR_TEXT};
        font-size: 26px;
        font-weight: 700;
    }}
    QLabel#StatLabel {{
        color: {COLOR_TEXT_MUTED};
        font-size: 12px;
    }}
    QLabel#Banner {{
        background-color: #2A2418;
        color: {COLOR_BRASS_HOVER};
        border: 1px solid {COLOR_BRASS};
        padding: 8px 12px;
        border-radius: 3px;
    }}
    QPushButton {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_BRASS};
        border: 1px solid {COLOR_BRASS};
        border-radius: 3px;
        padding: 7px 14px;
        min-height: 28px;
    }}
    QPushButton:hover {{
        background-color: #2C3340;
        color: {COLOR_BRASS_HOVER};
        border-color: {COLOR_BRASS_HOVER};
    }}
    QPushButton:pressed {{
        background-color: #1C212B;
    }}
    QPushButton:disabled {{
        color: {COLOR_TEXT_MUTED};
        border-color: {COLOR_BORDER};
        background-color: {COLOR_PANEL};
    }}
    QPushButton#PrimaryButton {{
        background-color: {COLOR_BRASS};
        color: {COLOR_BG};
        border: 1px solid {COLOR_BRASS};
        font-weight: 700;
        padding: 8px 16px;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {COLOR_BRASS_HOVER};
        border-color: {COLOR_BRASS_HOVER};
        color: {COLOR_BG};
    }}
    QPushButton#PrimaryButton:pressed {{
        background-color: #A07E3C;
    }}
    QPushButton#NavButton {{
        background-color: transparent;
        color: {COLOR_TEXT_MUTED};
        border: 1px solid transparent;
        text-align: left;
        padding: 10px 14px;
        font-size: 14px;
    }}
    QPushButton#NavButton:hover {{
        color: {COLOR_TEXT};
        background-color: {COLOR_SECONDARY};
        border: 1px solid {COLOR_BORDER};
    }}
    QPushButton#NavButton[active="true"] {{
        color: {COLOR_BG};
        background-color: {COLOR_BRASS};
        border: 1px solid {COLOR_BRASS};
        font-weight: 700;
    }}
    QPushButton#DangerButton {{
        background-color: {COLOR_SECONDARY};
        color: #D7A0A8;
        border: 1px solid #8F3D4C;
    }}
    QPushButton#DangerButton:hover {{
        background-color: #3A2428;
        color: #F0C8CE;
    }}
    QPushButton#DifficultyButton {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        min-width: 110px;
    }}
    QPushButton#DifficultyButton:checked {{
        background-color: {COLOR_BRASS};
        color: {COLOR_BG};
        border: 1px solid {COLOR_BRASS};
        font-weight: 700;
    }}
    QPushButton#FilterButton {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        padding: 6px 12px;
    }}
    QPushButton#FilterButton:checked {{
        background-color: {COLOR_BRASS};
        color: {COLOR_BG};
        border: 1px solid {COLOR_BRASS};
        font-weight: 700;
    }}
    QComboBox, QDateEdit, QSpinBox, QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: {COLOR_BG};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        border-radius: 3px;
        padding: 5px 8px;
        min-height: 26px;
        selection-background-color: {COLOR_BRASS};
        selection-color: {COLOR_BG};
    }}
    QComboBox:hover, QDateEdit:hover, QSpinBox:hover, QLineEdit:hover, QTextEdit:hover {{
        border-color: {COLOR_BRASS};
    }}
    QComboBox QAbstractItemView {{
        background-color: {COLOR_PANEL};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        selection-background-color: {COLOR_BRASS};
        selection-color: {COLOR_BG};
    }}
    QTableWidget, QTableView, QListWidget {{
        background-color: {COLOR_PANEL};
        alternate-background-color: #1C2028;
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        gridline-color: {COLOR_BORDER};
        outline: none;
    }}
    QHeaderView::section {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT_MUTED};
        border: none;
        border-bottom: 1px solid {COLOR_BORDER};
        border-right: 1px solid {COLOR_BORDER};
        padding: 6px 8px;
        font-weight: 700;
    }}
    QTableWidget::item:selected, QListWidget::item:selected {{
        background-color: #2A3140;
        color: {COLOR_TEXT};
    }}
    QScrollBar:vertical {{
        background: {COLOR_BG};
        width: 10px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {COLOR_BORDER};
        min-height: 24px;
        border-radius: 4px;
    }}
    QScrollBar:horizontal {{
        background: {COLOR_BG};
        height: 10px;
    }}
    QScrollBar::handle:horizontal {{
        background: {COLOR_BORDER};
        min-width: 24px;
        border-radius: 4px;
    }}
    QScrollBar::add-line, QScrollBar::sub-line {{
        width: 0;
        height: 0;
    }}
    QProgressBar {{
        background-color: {COLOR_BG};
        border: 1px solid {COLOR_BORDER};
        border-radius: 2px;
        text-align: center;
        color: {COLOR_TEXT};
        min-height: 12px;
    }}
    QProgressBar::chunk {{
        background-color: {COLOR_BRASS};
    }}
    QToolTip {{
        background-color: {COLOR_PANEL};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BRASS};
        padding: 6px;
    }}
    QSplitter::handle {{
        background-color: {COLOR_BORDER};
    }}
    QCheckBox {{
        color: {COLOR_TEXT};
        spacing: 8px;
    }}
    QGroupBox {{
        border: 1px solid {COLOR_BORDER};
        margin-top: 12px;
        padding: 10px;
        color: {COLOR_TEXT};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 8px;
        padding: 0 4px;
        color: {COLOR_TEXT_MUTED};
    }}
    """


def mix_with_background(hex_color: str, opacity: float, background: str = COLOR_BG) -> QColor:
    fg = QColor(hex_color)
    bg = QColor(background)
    opacity = max(0.0, min(1.0, opacity))
    return QColor(
        int(bg.red() + (fg.red() - bg.red()) * opacity),
        int(bg.green() + (fg.green() - bg.green()) * opacity),
        int(bg.blue() + (fg.blue() - bg.blue()) * opacity),
    )
