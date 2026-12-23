"""Σταθμισμένη προσπάθεια και επίπεδα σκίασης ημερολογίου."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from studytracker.constants import DIFFICULTY_FACTORS, SHADE_THRESHOLDS


def difficulty_factor(difficulty: int) -> float:
    try:
        return DIFFICULTY_FACTORS[int(difficulty)]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Η δυσκολία πρέπει να είναι ακέραιος από 1 έως 4.") from exc


def session_effort(duration_hours: float, difficulty: int) -> float:
    return float(duration_hours) * difficulty_factor(difficulty)


def daily_effort(sessions: Iterable[Mapping[str, Any]]) -> float:
    total = 0.0
    for session in sessions:
        total += session_effort(session["duration_hours"], session["difficulty"])
    return total


def shade_level(effort: float) -> int:
    """Επιστρέφει 0 για κενή ημέρα και 1–4 για τα επίπεδα σκίασης."""
    value = float(effort)
    if value <= 0:
        return 0
    low, mid, high = SHADE_THRESHOLDS
    if value < low:
        return 1
    if value < mid:
        return 2
    if value < high:
        return 3
    return 4


def shade_opacity(level: int) -> float:
    return {0: 0.0, 1: 0.38, 2: 0.58, 3: 0.78, 4: 1.0}.get(int(level), 0.0)
