"""Fetch DE-LU day-ahead prices from ENTSO-E and add them to the local database.

Run from the repo root: uv run --env-file .env python -m de_power_forecast.update
"""

import argparse
import os
from datetime import UTC, date, datetime

from entsoe import EntsoePandasClient

from de_power_forecast.ingest import fetch_day_ahead_prices
from de_power_forecast.market_time import delivery_day, delivery_day_bounds
from de_power_forecast.storage import connect, save_prices

# First delivery day with 15-minute prices; the evaluation period starts here.
FIRST_DAY = date(2025, 10, 1)


def main(argv: list[str] | None = None) -> None:
    """Fetch delivery days start..end (inclusive) and store new or changed prices."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        default=FIRST_DAY,
        help="first delivery day, YYYY-MM-DD (default: %(default)s)",
    )
    parser.add_argument(
        "--end",
        type=date.fromisoformat,
        help="last delivery day, inclusive (default: today in Brussels)",
    )
    args = parser.parse_args(argv)

    now = datetime.now(UTC)
    first_day, last_day = args.start, args.end or delivery_day(now)
    if first_day > last_day:
        parser.error(f"--start {first_day} is after the last day {last_day}")
    api_key = os.environ.get("ENTSOE_API_KEY")
    if not api_key:
        parser.error(
            "ENTSOE_API_KEY is not set; pass the env file: uv run --env-file .env"
        )

    start, _ = delivery_day_bounds(first_day)
    _, end = delivery_day_bounds(last_day)
    fetched = fetch_day_ahead_prices(EntsoePandasClient(api_key=api_key), start, end)
    with connect() as con:
        added = save_prices(con, fetched, fetched_at=now)
    print(
        f"{first_day} to {last_day}: {len(fetched)} periods fetched, {added} rows added"
    )


if __name__ == "__main__":
    main()
