"""Tests for storage: the add-only-changes rule and the DuckDB round trip."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import duckdb
import pandas as pd
import pytest

from de_power_forecast.storage import connect, load_prices, rows_to_add, save_prices

# Start of delivery day 17 Dec 2026 (Brussels), in UTC.
T = datetime(2026, 12, 16, 23, tzinfo=UTC)
MIN15 = timedelta(minutes=15)
FIRST_FETCH = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
SECOND_FETCH = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


def prices_from(start: datetime, prices: list[float]) -> pd.DataFrame:
    """Price table as `ingest` returns it: consecutive 15-minute periods from `start`."""
    return pd.DataFrame(
        {
            "timestamp_utc": pd.date_range(start, periods=len(prices), freq="15min"),
            "price_eur_mwh": pd.Series(prices, dtype="float64"),
            "resolution_minutes": pd.Series([15] * len(prices), dtype="int64"),
        }
    )


def assert_same_rows(result: pd.DataFrame, expected: pd.DataFrame) -> None:
    """Same rows and columns; row order and index are not part of the contract."""
    pd.testing.assert_frame_equal(
        result.sort_values("timestamp_utc").reset_index(drop=True),
        expected.sort_values("timestamp_utc").reset_index(drop=True),
    )


# --- rows_to_add (exercise) -------------------------------------------------------


def test_empty_store_adds_everything() -> None:
    fetched = prices_from(T, [50.0, 51.0, 52.0])
    assert_same_rows(rows_to_add(prices_from(T, []), fetched), fetched)


def test_same_data_again_adds_nothing() -> None:
    stored = prices_from(T, [50.0, 51.0, 52.0])
    fetched = prices_from(T, [50.0, 51.0, 52.0])
    assert_same_rows(rows_to_add(stored, fetched), prices_from(T, []))


def test_changed_price_adds_only_that_row() -> None:
    stored = prices_from(T, [50.0, 51.0, 52.0])
    fetched = prices_from(T, [50.0, 55.5, 52.0])
    assert_same_rows(rows_to_add(stored, fetched), prices_from(T + MIN15, [55.5]))


def test_new_periods_are_added() -> None:
    stored = prices_from(T, [50.0, 51.0])
    fetched = prices_from(T, [50.0, 51.0, 60.0, 61.0])
    assert_same_rows(
        rows_to_add(stored, fetched), prices_from(T + 2 * MIN15, [60.0, 61.0])
    )


def test_new_and_changed_rows_together() -> None:
    stored = prices_from(T, [50.0, 51.0])
    fetched = prices_from(T, [50.0, -3.2, 60.0])
    assert_same_rows(rows_to_add(stored, fetched), prices_from(T + MIN15, [-3.2, 60.0]))


def test_period_before_the_stored_ones_is_added() -> None:
    stored = prices_from(T, [50.0, 51.0])
    fetched = prices_from(T - MIN15, [49.0, 50.0, 51.0])
    assert_same_rows(rows_to_add(stored, fetched), prices_from(T - MIN15, [49.0]))


def test_stored_periods_outside_the_fetch_are_ignored() -> None:
    stored = prices_from(T, [50.0, 51.0, 52.0, 53.0])
    fetched = prices_from(T + 2 * MIN15, [52.0, 54.0])
    assert_same_rows(rows_to_add(stored, fetched), prices_from(T + 3 * MIN15, [54.0]))


# --- database round trip (needs rows_to_add) ----------------------------------


@pytest.fixture
def con() -> Iterator[duckdb.DuckDBPyConnection]:
    con = connect(":memory:")
    yield con
    con.close()


def row_count(con: duckdb.DuckDBPyConnection) -> int:
    row = con.execute("SELECT count(*) FROM day_ahead_prices").fetchone()
    assert row is not None
    return row[0]


def test_saved_prices_load_back_unchanged(con: duckdb.DuckDBPyConnection) -> None:
    fetched = prices_from(T, [50.0, 51.0, 52.0, 53.0])
    assert save_prices(con, fetched, FIRST_FETCH) == 4
    loaded = load_prices(con, T, T + 4 * MIN15)
    assert_same_rows(loaded, fetched)
    assert str(loaded["timestamp_utc"].dt.tz) == "UTC"


def test_saving_the_same_fetch_twice_adds_nothing(
    con: duckdb.DuckDBPyConnection,
) -> None:
    save_prices(con, prices_from(T, [50.0, 51.0, 52.0, 53.0]), FIRST_FETCH)
    assert save_prices(con, prices_from(T, [50.0, 51.0, 52.0, 53.0]), SECOND_FETCH) == 0
    assert row_count(con) == 4


def test_revised_price_is_kept_beside_the_old_one(
    con: duckdb.DuckDBPyConnection,
) -> None:
    save_prices(con, prices_from(T, [50.0, 51.0]), FIRST_FETCH)
    assert save_prices(con, prices_from(T, [50.0, 58.0]), SECOND_FETCH) == 1
    assert_same_rows(load_prices(con, T, T + 2 * MIN15), prices_from(T, [50.0, 58.0]))
    assert row_count(con) == 3


def test_load_returns_periods_in_start_end(con: duckdb.DuckDBPyConnection) -> None:
    save_prices(con, prices_from(T, [50.0, 51.0, 52.0, 53.0]), FIRST_FETCH)
    assert_same_rows(
        load_prices(con, T + MIN15, T + 3 * MIN15),
        prices_from(T + MIN15, [51.0, 52.0]),
    )


def test_naive_fetch_time_is_rejected(con: duckdb.DuckDBPyConnection) -> None:
    with pytest.raises(ValueError, match="naive"):
        save_prices(con, prices_from(T, [50.0]), datetime(2026, 12, 17, 12))  # noqa: DTZ001
