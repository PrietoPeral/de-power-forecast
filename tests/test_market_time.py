"""Tests for market_time. Brussels clock changes 2026: 29 Mar (23 h), 25 Oct (25 h)."""

from datetime import UTC, date, datetime, timedelta
from itertools import pairwise

import pytest

from de_power_forecast.market_time import (
    MARKET_TZ,
    QUARTER_HOUR,
    cutoff,
    delivery_day,
    delivery_day_bounds,
    quarter_hours,
)

WINTER = date(2026, 12, 13)
SUMMER = date(2026, 7, 1)
SPRING_FORWARD = date(2026, 3, 29)
FALL_BACK = date(2026, 10, 25)


def utc(y: int, m: int, d: int, h: int = 0, mi: int = 0) -> datetime:
    return datetime(y, m, d, h, mi, tzinfo=UTC)


def is_utc(ts: datetime) -> bool:
    # Aware datetimes compare by instant, so == alone does not prove UTC.
    return ts.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    ("day", "start", "end"),
    [
        (WINTER, utc(2026, 12, 12, 23), utc(2026, 12, 13, 23)),
        (SUMMER, utc(2026, 6, 30, 22), utc(2026, 7, 1, 22)),
        (SPRING_FORWARD, utc(2026, 3, 28, 23), utc(2026, 3, 29, 22)),
        (FALL_BACK, utc(2026, 10, 24, 22), utc(2026, 10, 25, 23)),
        (date(2027, 1, 1), utc(2026, 12, 31, 23), utc(2027, 1, 1, 23)),
    ],
    ids=["winter", "summer", "spring-forward", "fall-back", "new-year"],
)
def test_delivery_day_bounds(day: date, start: datetime, end: datetime) -> None:
    assert delivery_day_bounds(day) == (start, end)


@pytest.mark.parametrize("day", [WINTER, SUMMER, SPRING_FORWARD, FALL_BACK])
def test_delivery_day_bounds_are_utc(day: date) -> None:
    start, end = delivery_day_bounds(day)
    assert is_utc(start)
    assert is_utc(end)


@pytest.mark.parametrize(
    ("day", "hours"), [(WINTER, 24), (SPRING_FORWARD, 23), (FALL_BACK, 25)]
)
def test_delivery_day_length(day: date, hours: int) -> None:
    start, end = delivery_day_bounds(day)
    assert end - start == timedelta(hours=hours)


@pytest.mark.parametrize(
    ("day", "count"),
    [(WINTER, 96), (SUMMER, 96), (SPRING_FORWARD, 92), (FALL_BACK, 100)],
)
def test_quarter_hour_count(day: date, count: int) -> None:
    assert len(quarter_hours(day)) == count


@pytest.mark.parametrize("day", [WINTER, SPRING_FORWARD, FALL_BACK])
def test_quarter_hours_cover_the_day_without_gaps(day: date) -> None:
    qhs = quarter_hours(day)
    start, end = delivery_day_bounds(day)
    assert qhs[0] == start
    assert qhs[-1] == end - QUARTER_HOUR
    assert all(b - a == QUARTER_HOUR for a, b in pairwise(qhs))
    assert all(is_utc(q) for q in qhs)


def test_fall_back_day_has_two_quarter_hours_at_local_0200() -> None:
    # Local 02:00 occurs twice: CEST (00:00 UTC), then CET (01:00 UTC).
    qhs = quarter_hours(FALL_BACK)
    assert utc(2026, 10, 25, 0) in qhs
    assert utc(2026, 10, 25, 1) in qhs


@pytest.mark.parametrize(
    ("ts", "day"),
    [
        (utc(2026, 12, 12, 23), date(2026, 12, 13)),
        (utc(2026, 12, 12, 22, 59), date(2026, 12, 12)),
        (utc(2026, 6, 30, 22), date(2026, 7, 1)),
        (utc(2026, 10, 25, 22, 30), date(2026, 10, 25)),
        (utc(2026, 10, 25, 23), date(2026, 10, 26)),
    ],
    ids=["winter-start", "winter-before", "summer-start", "fall-back", "after"],
)
def test_delivery_day(ts: datetime, day: date) -> None:
    assert delivery_day(ts) == day


def test_delivery_day_accepts_any_aware_datetime() -> None:
    assert delivery_day(datetime(2026, 12, 13, tzinfo=MARKET_TZ)) == WINTER


def test_delivery_day_rejects_naive_datetime() -> None:
    naive = datetime(2026, 12, 13, 12, 0)  # noqa: DTZ001
    with pytest.raises(ValueError, match="naive"):
        delivery_day(naive)


@pytest.mark.parametrize("day", [WINTER, SPRING_FORWARD, FALL_BACK])
def test_every_quarter_hour_belongs_to_its_day(day: date) -> None:
    assert all(delivery_day(q) == day for q in quarter_hours(day))


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 12, 14), utc(2026, 12, 13, 11)),
        (date(2026, 7, 1), utc(2026, 6, 30, 10)),
        (date(2026, 3, 29), utc(2026, 3, 28, 11)),
        (date(2026, 3, 30), utc(2026, 3, 29, 10)),
        (date(2026, 10, 25), utc(2026, 10, 24, 10)),
        (date(2026, 10, 26), utc(2026, 10, 25, 11)),
        (date(2027, 1, 1), utc(2026, 12, 31, 11)),
    ],
    ids=["winter", "summer", "before-spring", "spring", "before-fall", "fall", "ny"],
)
def test_cutoff(day: date, expected: datetime) -> None:
    result = cutoff(day)
    assert result == expected
    assert is_utc(result)
