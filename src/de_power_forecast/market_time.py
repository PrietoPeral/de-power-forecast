"""Delivery days, quarter-hours and the forecast cutoff as UTC instants.

The market runs on Brussels local time; storage is UTC. Rules:
docs/methodology/evaluation-protocol.md.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MARKET_TZ = ZoneInfo("Europe/Brussels")
QUARTER_HOUR = timedelta(minutes=15)


def delivery_day_bounds(day: date) -> tuple[datetime, datetime]:
    """UTC start (inclusive) and end (exclusive) of delivery day `day`."""
    _day_beginning = datetime.combine(day, time(0, 0), tzinfo=MARKET_TZ)
    _day_beginning = _day_beginning.astimezone(UTC)

    _day_end = datetime.combine(day + timedelta(days=1), time(0, 0), tzinfo=MARKET_TZ)
    _day_end = _day_end.astimezone(UTC)

    return (_day_beginning, _day_end)


def quarter_hours(day: date) -> list[datetime]:
    """UTC start of each quarter-hour of `day`: 96, or 92/100 on clock-change days."""
    [_day_beginning, _day_end] = delivery_day_bounds(day)
    _delta = _day_end - _day_beginning
    x = _delta // QUARTER_HOUR
    _quarter_lst = []

    for i in range(x):
        _quarter_lst.append(_day_beginning + i * QUARTER_HOUR)

    return _quarter_lst


def delivery_day(ts: datetime) -> date:
    """Delivery day containing `ts`. Raises ValueError if `ts` is naive."""
    if ts.tzinfo is None:
        raise ValueError("No timezone information included, naive")

    _date = ts.astimezone(MARKET_TZ)
    _date = _date.date()

    return _date


def cutoff(day: date) -> datetime:
    """Information cutoff for `day`: 12:00 Brussels time on the day before, in UTC."""
    _cutoff = datetime.combine(day - timedelta(days=1), time(12, 0), tzinfo=MARKET_TZ)
    _cutoff = _cutoff.astimezone(UTC)

    return _cutoff
