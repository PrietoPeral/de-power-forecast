"""Tests for the update command's planning: where to start and how to split."""

from datetime import UTC, date, datetime

import pandas as pd
import pytest

from de_power_forecast.ingest import expected_timestamps
from de_power_forecast.market_time import delivery_day_bounds
from de_power_forecast.update import (
    FIRST_DAY,
    default_start,
    describe_missing,
    month_chunks,
)

TODAY = date(2026, 12, 17)


def stored_days(first: date, last: date) -> pd.Series:
    """Complete 15-minute periods of delivery days first..last, as stored."""
    start, _ = delivery_day_bounds(first)
    _, end = delivery_day_bounds(last)
    return pd.Series(expected_timestamps(start, end))


def test_empty_store_starts_at_first_day() -> None:
    assert default_start(pd.Series([], dtype="datetime64[us, UTC]"), TODAY) == FIRST_DAY


def test_complete_store_restarts_a_week_before_last_day() -> None:
    assert default_start(stored_days(FIRST_DAY, TODAY), TODAY) == date(2026, 12, 10)


def test_daily_run_starts_a_week_before_last_stored_day() -> None:
    stored = stored_days(FIRST_DAY, date(2026, 12, 16))
    assert default_start(stored, TODAY) == date(2026, 12, 9)


def test_gap_after_a_stopped_backfill_is_filled_first() -> None:
    stored = pd.concat(
        [
            stored_days(FIRST_DAY, date(2025, 12, 31)),
            stored_days(date(2026, 12, 16), TODAY),
        ]
    )
    assert default_start(stored, TODAY) == date(2026, 1, 1)


def test_single_missing_quarter_hour_restarts_at_its_day() -> None:
    stored = stored_days(FIRST_DAY, TODAY)
    stored = stored[stored != datetime(2026, 3, 15, 12, 0, tzinfo=UTC)]
    assert default_start(stored, TODAY) == date(2026, 3, 15)


@pytest.mark.parametrize(
    ("first", "last", "expected"),
    [
        (date(2026, 12, 10), date(2026, 12, 10), [(date(2026, 12, 10),) * 2]),
        (
            date(2026, 12, 10),
            date(2026, 12, 17),
            [(date(2026, 12, 10), date(2026, 12, 17))],
        ),
        (
            date(2025, 10, 15),
            date(2025, 12, 3),
            [
                (date(2025, 10, 15), date(2025, 10, 31)),
                (date(2025, 11, 1), date(2025, 11, 30)),
                (date(2025, 12, 1), date(2025, 12, 3)),
            ],
        ),
        (
            date(2025, 12, 20),
            date(2026, 2, 28),
            [
                (date(2025, 12, 20), date(2025, 12, 31)),
                (date(2026, 1, 1), date(2026, 1, 31)),
                (date(2026, 2, 1), date(2026, 2, 28)),
            ],
        ),
        (date(2026, 12, 18), date(2026, 12, 17), []),
    ],
    ids=["one-day", "within-month", "three-months", "over-new-year", "empty"],
)
def test_month_chunks(
    first: date, last: date, expected: list[tuple[date, date]]
) -> None:
    assert month_chunks(first, last) == expected


def test_describe_missing_groups_by_brussels_day() -> None:
    missing = pd.DatetimeIndex(
        [
            datetime(2026, 11, 20, 23, 0, tzinfo=UTC),  # 21 Nov in Brussels
            datetime(2026, 11, 20, 23, 15, tzinfo=UTC),
            datetime(2026, 11, 22, 10, 0, tzinfo=UTC),
        ]
    )
    assert describe_missing(missing) == "2026-11-21 (2 periods), 2026-11-22 (1 periods)"
