"""Classic dark academic theme and Times New Roman typography."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from studytracker.constants import (
    COLOR_BG,
    COLOR_BORDER,
    COLOR_BRASS,
    COLOR_BRASS_HOVER,
    COLOR_CHART_BAR,
    COLOR_DANGER,
    COLOR_FILTER_ACTIVE,
    COLOR_LOCKED,
    COLOR_NAV_ACTIVE,
    COLOR_NEGATIVE,
    COLOR_PANEL,
    COLOR_PARCHMENT,
    COLOR_POSITIVE,
    COLOR_PROGRESS,
    COLOR_REWARD_BORDER,
    COLOR_ROW_ALT,
    COLOR_SECONDARY,
    COLOR_SELECTION,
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
    font.setPixelSize(size)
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
    palette.setColor(QPalette.ColorRole.Window, bg)
    palette.setColor(QPalette.ColorRole.WindowText, text)
    palette.setColor(QPalette.ColorRole.Base, panel)
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(COLOR_SECONDARY))
    palette.setColor(QPalette.ColorRole.Text, text)
    palette.setColor(QPalette.ColorRole.Button, QColor(COLOR_SECONDARY))
    palette.setColor(QPalette.ColorRole.ButtonText, text)
    palette.setColor(QPalette.ColorRole.Highlight, QColor(COLOR_SELECTION))
    palette.setColor(QPalette.ColorRole.HighlightedText, text)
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
        font-size: 12px;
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
    QFrame#Card[unlocked="true"] {{
        background-color: #1A1C20;
        border: 1px solid {COLOR_REWARD_BORDER};
    }}
    QFrame#Card[unlocked="false"] {{
        background-color: #16191F;
        border: 1px solid {COLOR_LOCKED};
    }}
    QLabel#AppTitle {{
        color: {COLOR_TEXT};
        font-size: 20px;
        font-weight: 700;
        letter-spacing: 0.5px;
    }}
    QLabel#AppSubtitle, QLabel#LedgerMark {{
        color: {COLOR_TEXT_MUTED};
        font-size: 12px;
    }}
    QLabel#SectionTitle {{
        color: {COLOR_TEXT};
        font-size: 20px;
        font-weight: 700;
    }}
    QLabel#SubsectionTitle {{
        color: {COLOR_PARCHMENT};
        font-size: 16px;
        font-weight: 700;
        padding-top: 8px;
        padding-bottom: 2px;
    }}
    QLabel#Muted {{
        color: {COLOR_TEXT_MUTED};
        font-size: 12px;
    }}
    QLabel#Muted[tone="positive"] {{
        color: {COLOR_POSITIVE};
    }}
    QLabel#Muted[tone="negative"] {{
        color: {COLOR_NEGATIVE};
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
    QLabel#RewardTitle {{
        color: {COLOR_TEXT};
        font-size: 16px;
        font-weight: 700;
    }}
    QLabel#RewardSeal {{
        color: {COLOR_TEXT_MUTED};
        letter-spacing: 1.6px;
        font-size: 12px;
    }}
    QLabel#RewardSeal[unlocked="true"] {{
        color: {COLOR_PARCHMENT};
        font-weight: 700;
    }}
    QLabel#RewardRepeat {{
        color: {COLOR_TEXT_MUTED};
        font-size: 12px;
        letter-spacing: 0.4px;
    }}
    QLabel#CompletionLine {{
        color: {COLOR_PARCHMENT};
        font-size: 12px;
        font-style: italic;
    }}
    QLabel#PlanGroupTitle {{
        color: {COLOR_PARCHMENT};
        font-size: 14px;
        font-weight: 700;
    }}
    QLabel#PlanGroupTitle[tone="negative"] {{
        color: {COLOR_NEGATIVE};
    }}
    QScrollArea {{
        background-color: transparent;
        border: none;
    }}
    QLabel#CourseName {{
        font-size: 14px;
        font-weight: 700;
    }}
    QLabel#Banner {{
        background-color: #1E222B;
        color: {COLOR_PARCHMENT};
        border: 1px solid {COLOR_REWARD_BORDER};
        padding: 8px 12px;
        border-radius: 3px;
        font-size: 14px;
    }}
    QLabel#DurationLabel {{
        color: {COLOR_TEXT_MUTED};
        font-size: 14px;
        padding-left: 8px;
    }}
    QFrame#SectionRule {{
        background-color: {COLOR_REWARD_BORDER};
        max-height: 1px;
        min-height: 1px;
        border: none;
    }}
    QPushButton {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        border-radius: 3px;
        padding: 7px 14px;
        min-height: 28px;
        font-size: 14px;
    }}
    QPushButton:hover {{
        background-color: #2C3340;
        color: {COLOR_TEXT};
        border-color: {COLOR_PARCHMENT};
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
        font-size: 14px;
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
        border-left: 3px solid transparent;
        text-align: left;
        padding: 10px 14px;
        font-size: 14px;
    }}
    QPushButton#NavButton:hover {{
        color: {COLOR_TEXT};
        background-color: {COLOR_SECONDARY};
        border: 1px solid {COLOR_BORDER};
        border-left: 3px solid {COLOR_BORDER};
    }}
    QPushButton#NavButton[active="true"] {{
        color: {COLOR_TEXT};
        background-color: {COLOR_NAV_ACTIVE};
        border: 1px solid transparent;
        border-left: 3px solid {COLOR_PARCHMENT};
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
    QPushButton#GhostButton, QPushButton#GhostDangerButton {{
        background-color: transparent;
        border: none;
        padding: 4px 8px;
        min-height: 22px;
        font-size: 12px;
        color: {COLOR_TEXT_MUTED};
    }}
    QPushButton#GhostButton:hover {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT};
        border: none;
    }}
    QPushButton#GhostDangerButton {{
        color: #C47A84;
    }}
    QPushButton#GhostDangerButton:hover {{
        background-color: #3A2428;
        color: #F0C8CE;
        border: none;
    }}
    QPushButton#DifficultyButton {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        min-width: 110px;
        font-size: 12px;
    }}
    QPushButton#DifficultyButton:checked {{
        background-color: {COLOR_FILTER_ACTIVE};
        color: {COLOR_PARCHMENT};
        border: 1px solid {COLOR_PARCHMENT};
        font-weight: 700;
    }}
    QPushButton#FilterButton {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        padding: 6px 12px;
        font-size: 12px;
    }}
    QPushButton#FilterButton:checked {{
        background-color: {COLOR_FILTER_ACTIVE};
        color: {COLOR_PARCHMENT};
        border: 1px solid {COLOR_BORDER};
        border-bottom: 2px solid {COLOR_PARCHMENT};
        font-weight: 700;
    }}
    QPushButton#CourseLegendButton {{
        background-color: transparent;
        border: 1px solid transparent;
        text-align: left;
        padding: 4px 8px;
        min-height: 22px;
        font-size: 12px;
        color: {COLOR_TEXT};
    }}
    QPushButton#CourseLegendButton:hover {{
        background-color: {COLOR_SECONDARY};
        border: 1px solid {COLOR_BORDER};
        color: {COLOR_TEXT};
    }}
    QPushButton#ColorChip {{
        min-width: 28px;
        max-width: 28px;
        min-height: 28px;
        max-height: 28px;
        padding: 0;
        border-radius: 3px;
        border: 1px solid {COLOR_BORDER};
    }}
    QPushButton#ColorChip[selected="true"] {{
        border: 2px solid {COLOR_PARCHMENT};
    }}
    QComboBox, QDateEdit, QSpinBox, QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: {COLOR_BG};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        border-radius: 3px;
        padding: 5px 8px;
        min-height: 26px;
        font-size: 14px;
        selection-background-color: {COLOR_SELECTION};
        selection-color: {COLOR_TEXT};
    }}
    QComboBox:hover, QDateEdit:hover, QSpinBox:hover, QLineEdit:hover, QTextEdit:hover {{
        border-color: {COLOR_PARCHMENT};
    }}
    QComboBox QAbstractItemView {{
        background-color: {COLOR_PANEL};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        selection-background-color: {COLOR_SELECTION};
        selection-color: {COLOR_TEXT};
    }}
    QTableWidget, QTableView, QListWidget {{
        background-color: {COLOR_PANEL};
        alternate-background-color: {COLOR_ROW_ALT};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        gridline-color: {COLOR_BORDER};
        outline: none;
        font-size: 12px;
    }}
    QHeaderView::section {{
        background-color: {COLOR_SECONDARY};
        color: {COLOR_TEXT_MUTED};
        border: none;
        border-bottom: 1px solid {COLOR_BORDER};
        border-right: 1px solid {COLOR_BORDER};
        padding: 6px 8px;
        font-weight: 700;
        font-size: 12px;
    }}
    QTableWidget::item:selected, QListWidget::item:selected {{
        background-color: {COLOR_SELECTION};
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
        background-color: {COLOR_PROGRESS};
    }}
    QToolTip {{
        background-color: {COLOR_PANEL};
        color: {COLOR_TEXT};
        border: 1px solid {COLOR_BORDER};
        padding: 6px;
        font-size: 12px;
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
    QStatusBar {{
        background-color: {COLOR_PANEL};
        color: {COLOR_TEXT_MUTED};
        border-top: 1px solid {COLOR_BORDER};
        font-size: 12px;
    }}
    QStatusBar QLabel {{
        color: {COLOR_TEXT_MUTED};
        font-size: 12px;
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


# Chart token kept here so views do not scatter hex values.
CHART_BAR_COLOR = COLOR_CHART_BAR
DANGER_COLOR = COLOR_DANGER
