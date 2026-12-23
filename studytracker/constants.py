"""Σταθερές πεδίου, παλέτα και κείμενα διεπαφής."""

from __future__ import annotations

EXAM_PERIODS = ("Χειμερινή", "Εαρινή", "Σεπτεμβρίου")
EXAM_PERIOD_FILTERS = ("Όλες",) + EXAM_PERIODS

COURSE_STATUSES = ("Ενεργό", "Περασμένο", "Επανεξέταση")

DIFFICULTY_LABELS = {
    1: "Εύκολο",
    2: "Μέτριο",
    3: "Δύσκολο",
    4: "Πολύ δύσκολο",
}

DIFFICULTY_FACTORS = {
    1: 1.0,
    2: 1.2,
    3: 1.45,
    4: 1.7,
}

# Επίπεδα σκίασης με βάση την ημερήσια σταθμισμένη προσπάθεια.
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

WEEKDAY_LABELS_SHORT = ("Δε", "Τρ", "Τε", "Πε", "Πα", "Σα", "Κυ")
WEEKDAY_LABELS_FULL = (
    "Δευτέρα",
    "Τρίτη",
    "Τετάρτη",
    "Πέμπτη",
    "Παρασκευή",
    "Σάββατο",
    "Κυριακή",
)

MONTH_LABELS_SHORT = (
    "Ιαν",
    "Φεβ",
    "Μάρ",
    "Απρ",
    "Μάι",
    "Ιούν",
    "Ιούλ",
    "Αύγ",
    "Σεπ",
    "Οκτ",
    "Νοέ",
    "Δεκ",
)

MONTH_LABELS_FULL = (
    "Ιανουαρίου",
    "Φεβρουαρίου",
    "Μαρτίου",
    "Απριλίου",
    "Μαΐου",
    "Ιουνίου",
    "Ιουλίου",
    "Αυγούστου",
    "Σεπτεμβρίου",
    "Οκτωβρίου",
    "Νοεμβρίου",
    "Δεκεμβρίου",
)

HALF_HOUR_TIMES = tuple(
    f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 30)
)

# Χρώματα θέματος
COLOR_BG = "#111317"
COLOR_PANEL = "#181B21"
COLOR_BORDER = "#2A2F3A"
COLOR_TEXT = "#EAE4D7"
COLOR_TEXT_MUTED = "#9E988B"
COLOR_BRASS = "#B8924A"
COLOR_BRASS_HOVER = "#C9A45C"
COLOR_SECONDARY = "#232833"
COLOR_EMPTY_CELL = "#1C2028"
COLOR_LOCKED = "#2A303A"
COLOR_DANGER = "#8F3D4C"

FONT_FAMILIES = (
    "Times New Roman",
    "Tinos",
    "Liberation Serif",
    "DejaVu Serif",
    "Nimbus Roman",
    "FreeSerif",
    "serif",
)

NAV_OVERVIEW = "Επισκόπηση"
NAV_COURSES = "Μαθήματα"
NAV_REWARDS = "Διακρίσεις"
NAV_DATA = "Δεδομένα"
