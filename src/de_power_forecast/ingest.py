"""Fetch DE-LU day-ahead prices from ENTSO-E as a checked UTC table."""

from datetime import UTC, datetime

import pandas as pd
from entsoe import EntsoePandasClient

AREA = "DE_LU"
# First 15-minute delivery period of the day-ahead auction: 1 Oct 2025, 00:00 Brussels.
QUARTER_HOUR_GOLIVE = datetime(2025, 9, 30, 22, tzinfo=UTC)


class PriceDataError(ValueError):
    """Fetched prices are not a clean grid of UTC periods (gaps aside)."""


def fetch_day_ahead_prices(
    client: EntsoePandasClient, start: datetime, end: datetime
) -> pd.DataFrame:
    """Prices for delivery periods starting in [start, end), one row per period.

    ENTSO-E can lack periods; those rows are absent (see `missing_periods`).
    """
    start, end = _grid_aligned_utc(start), _grid_aligned_utc(end)
    series = client.query_day_ahead_prices(
        AREA, start=pd.to_datetime(start), end=pd.to_datetime(end)
    )
    if not isinstance(series, pd.Series):
        raise PriceDataError(f"expected a price series, got {type(series).__name__}")
    table = to_price_table(series, start, end)
    check_prices(table, start, end)
    return table


def to_price_table(series: pd.Series, start: datetime, end: datetime) -> pd.DataFrame:
    """Columns timestamp_utc, price_eur_mwh, resolution_minutes; rows in [start, end)."""
    table = pd.DataFrame(
        {
            "timestamp_utc": pd.DatetimeIndex(series.index).tz_convert("UTC"),
            "price_eur_mwh": series.to_numpy(dtype=float),
        }
    )
    # entsoe-py includes a period starting exactly at `end`.
    in_range = (table["timestamp_utc"] >= start) & (table["timestamp_utc"] < end)
    table = table[in_range].reset_index(drop=True)
    table["resolution_minutes"] = 15
    table.loc[table["timestamp_utc"] < QUARTER_HOUR_GOLIVE, "resolution_minutes"] = 60
    return table


def expected_timestamps(start: datetime, end: datetime) -> pd.DatetimeIndex:
    """Period starts in [start, end): hourly before the 15-minute go-live, then 15 min."""
    hourly = pd.date_range(
        start, min(end, QUARTER_HOUR_GOLIVE), freq="h", inclusive="left"
    )
    quarter = pd.date_range(
        max(start, QUARTER_HOUR_GOLIVE), end, freq="15min", inclusive="left"
    )
    return pd.DatetimeIndex(hourly.append(quarter))


def check_prices(table: pd.DataFrame, start: datetime, end: datetime) -> None:
    """Raise PriceDataError unless every row is one price for an expected UTC period.

    Missing periods are allowed: ENTSO-E has real gaps; `missing_periods` lists them.
    """
    ts = pd.DatetimeIndex(table["timestamp_utc"])
    if str(ts.tz) != "UTC":
        raise PriceDataError(f"timestamps not in UTC: {ts.tz}")
    if ts.has_duplicates:
        raise PriceDataError(f"duplicate periods: {list(ts[ts.duplicated()][:3])}")
    if table["price_eur_mwh"].isna().any():
        raise PriceDataError("missing price values")
    extra = ts.difference(expected_timestamps(start, end))
    if len(extra):
        raise PriceDataError(
            f"{len(extra)} unexpected periods (first: {list(extra[:3])})"
        )


def missing_periods(
    table: pd.DataFrame, start: datetime, end: datetime
) -> pd.DatetimeIndex:
    """Expected periods in [start, end) that `table` has no row for, sorted."""
    present = pd.DatetimeIndex(table["timestamp_utc"])
    return pd.DatetimeIndex(expected_timestamps(start, end).difference(present))


def _grid_aligned_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError(f"naive datetime: {dt}")
    dt = dt.astimezone(UTC)
    step_minutes = 60 if dt < QUARTER_HOUR_GOLIVE else 15
    if dt.minute % step_minutes or dt.second or dt.microsecond:
        raise ValueError(f"{dt} is not on the {step_minutes}-minute delivery grid")
    return dt
