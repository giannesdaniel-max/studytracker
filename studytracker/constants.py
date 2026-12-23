"""Domain constants, palette, and interface copy."""

from __future__ import annotations

EXAM_PERIODS = ("Winter", "Spring", "September")
EXAM_PERIOD_FILTERS = ("All",) + EXAM_PERIODS
FILTER_ALL = "All"
FILTER_ALL_YEARS = "All Years"

COURSE_STATUSES = ("Active", "Passed", "Retake")
DEFAULT_COURSE_STATUS = "Active"
DEFAULT_EXAM_PERIOD = "Winter"

# Legacy Greek keys kept so existing SQLite files remain readable.
LEGACY_EXAM_PERIODS = {
    "Χειμερινή": "Winter",
    "Εαρινή": "Spring",
    "Σεπτεμβρίου": "September",
}
LEGACY_COURSE_STATUSES = {
    "Ενεργό": "Active",
    "Περασμένο": "Passed",
    "Επανεξέταση": "Retake",
}
LEGACY_FILTER_ALL = "Όλες"

DIFFICULTY_LABELS = {
    1: "Easy",
    2: "Medium",
    3: "Hard",
    4: "Very Hard",
}

DIFFICULTY_FACTORS = {
    1: 1.0,
    2: 1.2,
    3: 1.45,
    4: 1.7,
}

# Shade levels based on daily weighted effort.
SHADE_THRESHOLDS = (2.0, 4.5, 7.5)

COURSE_PALETTE = (
    ("Forest Pine", "#3D7A5E"),
    ("Burgundy", "#8F3D4C"),
    ("Prussian Blue", "#3B628F"),
    ("Ochre", "#B0883E"),
    ("Plum", "#724D82"),
    ("Deep Teal", "#3B7D82"),
    ("Terracotta", "#A65B3E"),
    ("Olive Slate", "#6D7A45"),
)

PALETTE_HEX = tuple(color for _, color in COURSE_PALETTE)

WEEKDAY_LABELS_SHORT = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
WEEKDAY_LABELS_FULL = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

MONTH_LABELS_SHORT = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)

MONTH_LABELS_FULL = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

HALF_HOUR_TIMES = tuple(
    f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 30)
)

# Theme colours
COLOR_BG = "#111317"
COLOR_PANEL = "#181B21"
COLOR_BORDER = "#2A2F3A"
COLOR_TEXT = "#EAE4D7"
COLOR_TEXT_MUTED = "#9DA3AE"
COLOR_BRASS = "#B8924A"
COLOR_BRASS_HOVER = "#C9A45A"
COLOR_SECONDARY = "#232833"
COLOR_EMPTY_CELL = "#1C2028"
COLOR_LOCKED = "#2A303A"
COLOR_DANGER = "#8F3D4C"
COLOR_NAV_ACTIVE = "#1E222B"
COLOR_PARCHMENT = "#D8C9A8"
COLOR_FILTER_ACTIVE = "#252B36"
COLOR_CHART_BAR = "#5A7D8C"
COLOR_REWARD_BORDER = "#4A4436"
COLOR_PROGRESS = "#7A7568"
COLOR_EFFORT_RAMP = "#C8C2B4"
COLOR_POSITIVE = "#8FBF9F"
COLOR_NEGATIVE = "#C47A84"
COLOR_ROW_ALT = "#1C2028"
COLOR_SELECTION = "#2A3140"

FONT_FAMILIES = (
    "Times New Roman",
    "Tinos",
    "Liberation Serif",
    "DejaVu Serif",
    "Nimbus Roman",
    "FreeSerif",
    "serif",
)

NAV_OVERVIEW = "Overview"
NAV_COURSES = "Courses"
NAV_REWARDS = "Rewards"
NAV_DATA = "Data"


def normalize_exam_period(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in ("", FILTER_ALL, LEGACY_FILTER_ALL):
        return FILTER_ALL if text in (FILTER_ALL, LEGACY_FILTER_ALL) else text
    return LEGACY_EXAM_PERIODS.get(text, text)


def normalize_course_status(value: str | None) -> str:
    text = (value or DEFAULT_COURSE_STATUS).strip()
    return LEGACY_COURSE_STATUSES.get(text, text)


def is_all_periods(value: str | None) -> bool:
    return value in (None, "", FILTER_ALL, LEGACY_FILTER_ALL)
