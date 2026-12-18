"""Tests for the dashboard: data shaping, the figure, and a headless run of the page."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from de_power_forecast import dashboard, storage
from de_power_forecast.dashboard import (
    period_labels,
    preset_range,
    price_figure,
    price_grid,
    step_points,
    summary_line,
    to_display,
)
from de_power_forecast.update import FIRST_DAY

# Start of delivery day 17 Dec 2026 (Berlin), in UTC.
T = datetime(2026, 12, 16, 23, tzinfo=UTC)
MIN15 = timedelta(minutes=15)
FETCHED_AT = datetime(2026, 12, 16, 12, tzinfo=UTC)


def prices_from(start: datetime, prices: list[float]) -> pd.DataFrame:
    """Price table as `storage.load_prices` returns it: consecutive 15-minute periods."""
    return pd.DataFrame(
        {
            "timestamp_utc": pd.date_range(start, periods=len(prices), freq="15min"),
            "price_eur_mwh": pd.Series(prices, dtype="float64"),
            "resolution_minutes": pd.Series([15] * len(prices), dtype="int64"),
        }
    )


# --- ranges and data shaping ------------------------------------------------------


def test_preset_ends_at_last_day_and_counts_it() -> None:
    assert preset_range("7 days", date(2026, 12, 18)) == (
        date(2026, 12, 12),
        date(2026, 12, 18),
    )


def test_preset_never_starts_before_first_day() -> None:
    assert preset_range("30 days", date(2025, 10, 3)) == (FIRST_DAY, date(2025, 10, 3))
    assert preset_range("All", date(2026, 12, 18))[0] == FIRST_DAY


def test_grid_has_every_period_with_nan_where_missing() -> None:
    stored = prices_from(T, [10.0, 20.0, 30.0]).drop(index=1)
    grid = price_grid(stored, T, T + 3 * MIN15)
    assert list(grid["timestamp_utc"]) == [T, T + MIN15, T + 2 * MIN15]
    assert list(grid["period_end_utc"]) == [T + MIN15, T + 2 * MIN15, T + 3 * MIN15]
    np.testing.assert_array_equal(grid["price_eur_mwh"], [10.0, np.nan, 30.0])


def test_step_line_is_flat_over_each_period() -> None:
    # Direction check: the price of period t holds from t to t + 15 min.
    grid = price_grid(prices_from(T, [10.0, 20.0]), T, T + 2 * MIN15)
    points = step_points(grid)
    assert list(points["x_utc"]) == [T, T + MIN15, T + 2 * MIN15]
    assert list(points["price_eur_mwh"]) == [10.0, 20.0, 20.0]


def test_step_line_breaks_at_a_gap_but_keeps_the_period_before() -> None:
    stored = prices_from(T, [10.0, 20.0, 30.0]).drop(index=1)
    points = step_points(price_grid(stored, T, T + 3 * MIN15))
    assert list(points["x_utc"]) == [
        T,
        T + MIN15,
        T + MIN15,
        T + 2 * MIN15,
        T + 3 * MIN15,
    ]
    np.testing.assert_array_equal(
        points["price_eur_mwh"], [10.0, 10.0, np.nan, 30.0, 30.0]
    )


def test_display_time_is_berlin_wall_time() -> None:
    shown = to_display(pd.Series([T, datetime(2026, 7, 1, 10, tzinfo=UTC)]))
    assert list(shown) == [
        pd.Timestamp("2026-12-17 00:00"),
        pd.Timestamp("2026-07-01 12:00"),
    ]


def test_summary_states_extremes_and_missing_count() -> None:
    stored = prices_from(T, [10.0, -5.0, 30.0, 0.0]).drop(index=3)
    line = summary_line(price_grid(stored, T, T + 4 * MIN15))
    assert "Mean **11.67**" in line
    assert "min **-5.00** (Thu 2026-12-17, 00:15-00:30 CET)" in line
    assert "max **30.00**" in line
    assert "1 period missing" in line


def test_labels_name_summer_time() -> None:
    summer = datetime(2026, 7, 1, 10, tzinfo=UTC)
    grid = price_grid(prices_from(summer, [1.0]), summer, summer + MIN15)
    assert list(period_labels(grid)) == ["Wed 2026-07-01, 12:00-12:15 CEST"]


def test_summary_without_prices() -> None:
    grid = price_grid(prices_from(T, []), T, T + MIN15)
    assert summary_line(grid) == "No prices stored in this range."


def test_figure_draws_prices_as_steps_in_berlin_time() -> None:
    fig = price_figure(price_grid(prices_from(T, [10.0, 20.0]), T, T + 2 * MIN15))
    line, hover = fig.data
    assert line.line.shape == "hv"
    assert pd.Timestamp(line.x[0]) == pd.Timestamp("2026-12-17 00:00")
    assert list(line.y) == [10.0, 20.0, 20.0]
    # Hover points sit mid-period, so the nearest one is the period under the cursor.
    assert pd.Timestamp(hover.x[0]) == pd.Timestamp("2026-12-17 00:07:30")
    assert list(hover.y) == [10.0, 20.0]


# --- read-only storage ----------------------------------------------------------


def test_read_only_connection_reads_and_cannot_write(tmp_path: Path) -> None:
    path = tmp_path / "prices.duckdb"
    with storage.connect(path) as con:
        storage.save_prices(con, prices_from(T, [10.0, 20.0]), FETCHED_AT)
    with storage.connect(path, read_only=True) as con:
        loaded = storage.load_prices(con, T, T + 2 * MIN15)
        assert list(loaded["price_eur_mwh"]) == [10.0, 20.0]
        with pytest.raises(duckdb.Error):
            con.execute("DELETE FROM day_ahead_prices")


# --- the page, run headless -------------------------------------------------------


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    path = tmp_path / "prices.duckdb"
    monkeypatch.setattr(storage, "DB_PATH", path)
    st.cache_data.clear()
    yield path
    st.cache_data.clear()


def run_page() -> AppTest:
    return AppTest.from_file(str(Path(dashboard.__file__)), default_timeout=30).run()


def test_page_shows_chart_of_stored_prices(db_path: Path) -> None:
    with storage.connect(db_path) as con:
        storage.save_prices(con, prices_from(T, [10.0, -5.0, 30.0]), FETCHED_AT)
    page = run_page()
    assert not page.exception
    assert len(page.get("plotly_chart")) == 1
    assert any("Mean **11.67**" in m.value for m in page.markdown)


def test_page_without_database_says_how_to_fetch(db_path: Path) -> None:
    page = run_page()
    assert not page.exception
    assert "No database yet" in page.info[0].value
