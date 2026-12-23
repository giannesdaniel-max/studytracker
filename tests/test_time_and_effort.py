"""Half-hour validation, duration, display formatting, and weighted effort."""

from __future__ import annotations

import pytest

from studytracker.effort import daily_effort, session_effort, shade_level
from studytracker.timeutil import (
    TimeValidationError,
    duration_hours,
    format_decimal,
    format_short_date,
    format_table_date,
    is_half_hour,
)


@pytest.mark.parametrize(
    "value,ok",
    [
        ("09:00", True),
        ("09:30", True),
        ("23:30", True),
        ("09:15", False),
        ("9:00", False),
        ("24:00", False),
        ("", False),
    ],
)
def test_half_hour_validation(value: str, ok: bool) -> None:
    assert is_half_hour(value) is ok


def test_duration_half_hour_steps() -> None:
    assert duration_hours("09:00", "09:30") == 0.5
    assert duration_hours("09:00", "11:30") == 2.5
    assert duration_hours("18:30", "21:00") == 2.5


def test_duration_rejects_invalid_ranges() -> None:
    with pytest.raises(TimeValidationError):
        duration_hours("11:00", "11:00")
    with pytest.raises(TimeValidationError):
        duration_hours("12:00", "11:00")
    with pytest.raises(TimeValidationError):
        duration_hours("09:15", "10:00")


def test_english_date_and_decimal_formatting() -> None:
    assert format_table_date("2026-12-21") == "21/12/2026"
    assert format_short_date("2026-12-23 11:58:49") == "23 Dec 2026"
    assert format_decimal(2.5) == "2.5"
    assert format_decimal(10.43, 2) == "10.43"


def test_session_effort_multipliers() -> None:
    assert session_effort(2.0, 1) == pytest.approx(2.0)
    assert session_effort(2.0, 2) == pytest.approx(2.4)
    assert session_effort(2.0, 3) == pytest.approx(2.9)
    assert session_effort(2.0, 4) == pytest.approx(3.4)


def test_daily_effort_sums_sessions() -> None:
    sessions = [
        {"duration_hours": 2.0, "difficulty": 1},
        {"duration_hours": 1.5, "difficulty": 4},
    ]
    assert daily_effort(sessions) == pytest.approx(2.0 + 1.5 * 1.7)


@pytest.mark.parametrize(
    "effort,level",
    [
        (0.0, 0),
        (0.5, 1),
        (1.99, 1),
        (2.0, 2),
        (4.49, 2),
        (4.5, 3),
        (7.49, 3),
        (7.5, 4),
        (12.0, 4),
    ],
)
def test_shade_levels(effort: float, level: int) -> None:
    assert shade_level(effort) == level
