"""Fetch DE-LU day-ahead prices from ENTSO-E into the local database, month by month.

Run from the repo root: uv run --env-file .env python -m de_power_forecast.update
Without --start it continues from the stored data; a stopped run resumes the same way.
"""

import argparse
import os
from collections import Counter
from datetime import UTC, date, datetime, timedelta

import pandas as pd
import requests
from entsoe import EntsoePandasClient
from entsoe.exceptions import NoMatchingDataError

from de_power_forecast.ingest import (
    expected_timestamps,
    fetch_day_ahead_prices,
    missing_periods,
)
from de_power_forecast.market_time import delivery_day, delivery_day_bounds
from de_power_forecast.storage import connect, load_prices, save_prices

# First delivery day with 15-minute prices; the evaluation period starts here.
FIRST_DAY = date(2025, 10, 1)
# Re-fetched on every run, so late revisions of recent prices are caught.
REVISION_WINDOW = timedelta(days=7)


def default_start(stored: pd.Series, today: date) -> date:
    """Day of the first period missing since FIRST_DAY up to `today`, but no later than
    REVISION_WINDOW before the last stored day. `stored`: UTC period starts."""
    if stored.empty:
        return FIRST_DAY
    start, _ = delivery_day_bounds(FIRST_DAY)
    _, end = delivery_day_bounds(today)
    revision_start = delivery_day(stored.max()) - REVISION_WINDOW
    missing = expected_timestamps(start, end).difference(pd.DatetimeIndex(stored))
    if missing.empty:
        return revision_start
    return min(delivery_day(missing[0]), revision_start)  # difference() sorts


def describe_missing(missing: pd.DatetimeIndex) -> str:
    """Missing periods per delivery day, e.g. '2026-11-21 (96 periods)'."""
    per_day = Counter(delivery_day(ts) for ts in missing)
    return ", ".join(f"{day} ({n} periods)" for day, n in sorted(per_day.items()))


def month_chunks(first_day: date, last_day: date) -> list[tuple[date, date]]:
    """first_day..last_day (inclusive) as consecutive calendar-month pieces, inclusive."""
    chunks = []
    chunk_first = first_day
    while chunk_first <= last_day:
        next_month = (chunk_first.replace(day=1) + timedelta(days=32)).replace(day=1)
        chunks.append((chunk_first, min(next_month - timedelta(days=1), last_day)))
        chunk_first = next_month
    return chunks


def main(argv: list[str] | None = None) -> None:
    """Fetch and store delivery days start..end, saving after each month."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        help="first delivery day, YYYY-MM-DD (default: the first missing day since "
        f"{FIRST_DAY}, at the latest a week before the last stored day)",
    )
    parser.add_argument(
        "--end",
        type=date.fromisoformat,
        help="last delivery day, inclusive (default: today in Brussels)",
    )
    args = parser.parse_args(argv)

    api_key = os.environ.get("ENTSOE_API_KEY")
    if not api_key:
        parser.error(
            "ENTSOE_API_KEY is not set; pass the env file: uv run --env-file .env"
        )
    today = delivery_day(datetime.now(UTC))
    if args.start is None:
        start, _ = delivery_day_bounds(FIRST_DAY)
        _, end = delivery_day_bounds(today)
        with connect() as con:
            stored = load_prices(con, start, end)["timestamp_utc"]
        first_day = default_start(stored, today)
    else:
        first_day = args.start
    last_day = args.end or today
    if first_day > last_day:
        parser.error(f"start {first_day} is after the last day {last_day}")

    client = EntsoePandasClient(api_key=api_key)
    gaps_seen = False
    for chunk_first, chunk_last in month_chunks(first_day, last_day):
        start, _ = delivery_day_bounds(chunk_first)
        _, end = delivery_day_bounds(chunk_last)
        try:
            fetched = fetch_day_ahead_prices(client, start, end)
        except NoMatchingDataError:
            print(f"{chunk_first} to {chunk_last}: no data from ENTSO-E", flush=True)
            gaps_seen = True
            continue
        except requests.RequestException as error:
            # Only the status: the error text contains the request URL.
            status = (
                "no answer" if error.response is None else error.response.status_code
            )
            raise SystemExit(
                f"{chunk_first} to {chunk_last}: ENTSO-E failed ({status}). "
                "Earlier months are saved; run again to continue."
            ) from None
        with connect() as con:
            added = save_prices(con, fetched, fetched_at=datetime.now(UTC))
        print(
            f"{chunk_first} to {chunk_last}: "
            f"{len(fetched)} periods fetched, {added} rows added",
            flush=True,
        )
        missing = missing_periods(fetched, start, end)
        if len(missing):
            print(f"  missing from ENTSO-E: {describe_missing(missing)}", flush=True)
            gaps_seen = True
    if gaps_seen:
        print("Gaps are not filled in; the next run asks ENTSO-E for them again.")


if __name__ == "__main__":
    main()
