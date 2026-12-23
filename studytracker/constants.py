"""Domain constants, palette, and interface copy."""

from __future__ import annotations

import re
from collections.abc import Iterable

EXAM_PERIODS = ("Winter", "Spring", "September")
EXAM_PERIOD_FILTERS = ("All",) + EXAM_PERIODS
FILTER_ALL = "All"
FILTER_ALL_YEARS = "All Years"

COURSE_STATUS_NOT_PASSED = "Not passed yet"
COURSE_STATUS_PASSED = "Passed"
COURSE_STATUS_RETAKE = "Retake"
COURSE_STATUSES = (COURSE_STATUS_NOT_PASSED, COURSE_STATUS_PASSED, COURSE_STATUS_RETAKE)
DEFAULT_COURSE_STATUS = COURSE_STATUS_NOT_PASSED
DEFAULT_EXAM_PERIOD = "Winter"
COURSE_PASS_FILTERS = ("All", "Passed", "Not passed", "Retake")
FILTER_PASSED = "Passed"
FILTER_NOT_PASSED = "Not passed"
FILTER_RETAKE = "Retake"

# Legacy Greek keys kept so existing SQLite files remain readable.
LEGACY_EXAM_PERIODS = {
    "Χειμερινή": "Winter",
    "Εαρινή": "Spring",
    "Σεπτεμβρίου": "September",
}
LEGACY_COURSE_STATUSES = {
    "Ενεργό": COURSE_STATUS_NOT_PASSED,
    "Περασμένο": COURSE_STATUS_PASSED,
    "Επανεξέταση": COURSE_STATUS_RETAKE,
    "Active": COURSE_STATUS_NOT_PASSED,
    "Not passed": COURSE_STATUS_NOT_PASSED,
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

# Classic academic colours calibrated for the charcoal theme and the
# four-level weighted-effort heatmap ramp. Original eight swatches are kept
# so existing course records retain their named colours.
COURSE_PALETTE = (
    ("Forest Pine", "#3D7A5E"),
    ("Moss", "#627F2E"),
    ("Olive Slate", "#6D7A45"),
    ("Sage", "#8AAA70"),
    ("Verdigris", "#2F9A84"),
    ("Deep Teal", "#3B7D82"),
    ("Petrol", "#245E70"),
    ("Cerulean", "#2F86A8"),
    ("Prussian Blue", "#3B628F"),
    ("Cadet", "#7A9BB4"),
    ("Slate", "#5C6C7A"),
    ("Indigo", "#4A58A4"),
    ("Wisteria", "#8A72B0"),
    ("Plum", "#724D82"),
    ("Mulberry", "#9A4C78"),
    ("Warm Rose", "#C47888"),
    ("Crimson", "#C24A62"),
    ("Burgundy", "#8F3D4C"),
    ("Rust", "#9A3C2C"),
    ("Terracotta", "#A65B3E"),
    ("Copper", "#C06E34"),
    ("Bronze", "#8A6230"),
    ("Ochre", "#B0883E"),
    ("Amber", "#CDB25A"),
)

PALETTE_HEX = tuple(color for _, color in COURSE_PALETTE)
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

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
NAV_PLAN = "Plan"
NAV_REWARDS = "Rewards"
NAV_DATA = "Data"

SEMESTER_MIN = 1
SEMESTER_MAX = 10
SEMESTER_UNSET_LABEL = "Not set"
COURSE_SEMESTERS = tuple(range(SEMESTER_MIN, SEMESTER_MAX + 1))


def normalize_exam_period(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in ("", FILTER_ALL, LEGACY_FILTER_ALL):
        return FILTER_ALL if text in (FILTER_ALL, LEGACY_FILTER_ALL) else text
    return LEGACY_EXAM_PERIODS.get(text, text)


def normalize_course_status(value: str | None) -> str:
    text = (value or DEFAULT_COURSE_STATUS).strip()
    mapped = LEGACY_COURSE_STATUSES.get(text, text)
    if mapped in COURSE_STATUSES:
        return mapped
    if mapped == COURSE_STATUS_PASSED:
        return COURSE_STATUS_PASSED
    return DEFAULT_COURSE_STATUS


def is_course_passed(status: str | None) -> bool:
    return normalize_course_status(status) == COURSE_STATUS_PASSED


def is_course_retake(status: str | None) -> bool:
    return normalize_course_status(status) == COURSE_STATUS_RETAKE


def is_all_periods(value: str | None) -> bool:
    return value in (None, "", FILTER_ALL, LEGACY_FILTER_ALL)


def normalize_hex_color(value: str | None) -> str:
    """Return an uppercase #RRGGBB colour, or raise ValueError."""
    text = (value or "").strip()
    if not HEX_COLOR_RE.fullmatch(text):
        raise ValueError("Colour must be a hexadecimal code in the form #RRGGBB.")
    return text.upper()


def normalize_semester(value: object | None) -> int | None:
    """Return a semester in 1–10, or None when unset."""
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if text in ("", SEMESTER_UNSET_LABEL, "—", "-"):
            return None
        value = text
    try:
        semester = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError("Semester must be an integer from 1 to 10.") from exc
    if semester < SEMESTER_MIN or semester > SEMESTER_MAX:
        raise ValueError("Semester must be an integer from 1 to 10.")
    return semester


def format_semester(value: int | None) -> str:
    if value is None:
        return "—"
    return str(int(value))


def next_palette_color(used_colors: Iterable[str] | None = None) -> str:
    """Pick the first unused palette colour, then cycle by course count."""
    used_list = [str(color).strip().upper() for color in (used_colors or []) if color]
    used = set(used_list)
    for color in PALETTE_HEX:
        if color.upper() not in used:
            return color
    return PALETTE_HEX[len(used_list) % len(PALETTE_HEX)]
