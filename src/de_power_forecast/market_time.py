"""Delivery days, quarter-hours and the forecast cutoff as UTC instants.

The market runs on Brussels local time; storage is UTC. Rules:
docs/methodology/evaluation-protocol.md.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

MARKET_TZ = ZoneInfo("Europe/Brussels")
QUARTER_HOUR = timedelta(minutes=15)


def delivery_day_bounds(day: date) -> tuple[datetime, datetime]:
    """UTC start (inclusive) and end (exclusive) of delivery day `day`."""
    raise NotImplementedError


def quarter_hours(day: date) -> list[datetime]:
    """UTC start of each quarter-hour of `day`: 96, or 92/100 on clock-change days."""
    raise NotImplementedError


def delivery_day(ts: datetime) -> date:
    """Delivery day containing `ts`. Raises ValueError if `ts` is naive."""
    raise NotImplementedError


def cutoff(day: date) -> datetime:
    """Information cutoff for `day`: 12:00 Brussels time on the day before, in UTC."""
    raise NotImplementedError
