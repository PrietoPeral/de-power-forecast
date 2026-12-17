"""Local DuckDB store for day-ahead prices; a fetch adds only new or changed prices."""

from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd

DB_PATH = Path("data/de_power.duckdb")

# One row per (period, fetch that first saw this price): revisions stay visible.
_CREATE_PRICES = """
CREATE TABLE IF NOT EXISTS day_ahead_prices (
    timestamp_utc      TIMESTAMPTZ NOT NULL,
    resolution_minutes SMALLINT    NOT NULL,
    price_eur_mwh      DOUBLE      NOT NULL,
    fetched_at_utc     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (timestamp_utc, fetched_at_utc)
)
"""
# insert_into matches columns by position.
_TABLE_COLUMNS = [
    "timestamp_utc",
    "resolution_minutes",
    "price_eur_mwh",
    "fetched_at_utc",
]

_LATEST_PRICES = """
SELECT timestamp_utc, price_eur_mwh, resolution_minutes::BIGINT AS resolution_minutes
FROM day_ahead_prices
WHERE timestamp_utc >= $start AND timestamp_utc < $end
QUALIFY row_number() OVER (PARTITION BY timestamp_utc ORDER BY fetched_at_utc DESC) = 1
ORDER BY timestamp_utc
"""


def connect(path: str | Path = DB_PATH) -> duckdb.DuckDBPyConnection:
    """Open the database (":memory:" for a throwaway one) with the price table in place."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    # TIMESTAMPTZ values come back in the session time zone, by default the machine's.
    con.execute("SET TimeZone = 'UTC'")
    con.execute(_CREATE_PRICES)
    return con


def load_prices(
    con: duckdb.DuckDBPyConnection, start: datetime, end: datetime
) -> pd.DataFrame:
    """Newest price per period starting in [start, end), as `ingest` returns them."""
    return con.execute(_LATEST_PRICES, {"start": start, "end": end}).df()


def save_prices(
    con: duckdb.DuckDBPyConnection, fetched: pd.DataFrame, fetched_at: datetime
) -> int:
    """Add the new and changed rows of `fetched`, stamped `fetched_at`; return their count."""
    if fetched_at.tzinfo is None:
        raise ValueError(f"naive fetched_at: {fetched_at}")
    if fetched.empty:
        return 0
    last = fetched["timestamp_utc"].idxmax()
    start = fetched["timestamp_utc"].min()
    end = fetched.at[last, "timestamp_utc"] + timedelta(
        minutes=int(fetched.at[last, "resolution_minutes"])
    )
    con.begin()
    try:
        stored = load_prices(con, start, end)
        new_rows = rows_to_add(stored, fetched).assign(fetched_at_utc=fetched_at)
        con.from_df(new_rows[_TABLE_COLUMNS]).insert_into("day_ahead_prices")
        con.commit()
    except BaseException:
        con.rollback()
        raise
    return len(new_rows)


def rows_to_add(stored: pd.DataFrame, fetched: pd.DataFrame) -> pd.DataFrame:
    """Rows of `fetched` whose period is not in `stored` or whose price differs from it.

    Both tables have the columns of `ingest.to_price_table`, one row per period. The result
    has the columns of `fetched`; its index does not matter.
    """
    raise NotImplementedError
