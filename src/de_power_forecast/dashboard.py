"""Local dashboard of stored DE-LU day-ahead prices.

Run from the repo root: uv run streamlit run src/de_power_forecast/dashboard.py
"""

from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from de_power_forecast import storage
from de_power_forecast.ingest import expected_timestamps
from de_power_forecast.market_time import (
    QUARTER_HOUR,
    delivery_day,
    delivery_day_bounds,
)
from de_power_forecast.update import FIRST_DAY

DISPLAY_TZ = "Europe/Berlin"
PRESETS: dict[str, int | None] = {"7 days": 7, "30 days": 30, "All": None}
CUSTOM = "Custom"

# dataviz reference palette, light mode.
SERIES = "#257de0"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
INK_SECONDARY = "#666666"

UPDATE_COMMAND = "uv run --env-file .env python -m de_power_forecast.update"


def preset_range(preset: str, last_day: date) -> tuple[date, date]:
    """First and last delivery day of `preset`, ending at `last_day`, not before FIRST_DAY."""
    days = PRESETS[preset]
    if days is None:
        return FIRST_DAY, last_day
    return max(FIRST_DAY, last_day - timedelta(days=days - 1)), last_day


def price_grid(prices: pd.DataFrame, start: datetime, end: datetime) -> pd.DataFrame:
    """One row per expected period in [start, end); price NaN where none is stored.

    Columns: timestamp_utc, period_end_utc, price_eur_mwh.
    """
    expected = expected_timestamps(start, end)
    price = prices.set_index("timestamp_utc")["price_eur_mwh"].reindex(expected)
    period_end = expected[1:].append(pd.DatetimeIndex([end]).tz_convert("UTC"))
    return pd.DataFrame(
        {
            "timestamp_utc": expected,
            "period_end_utc": period_end,
            "price_eur_mwh": price.to_numpy(),
        }
    )


def step_points(grid: pd.DataFrame) -> pd.DataFrame:
    """Points (x_utc, price) for an `hv` step line: flat over each period, broken at gaps."""
    price = grid["price_eur_mwh"]
    # Without an extra point at its end, the last period before a gap would not be drawn.
    run_end = price.notna() & price.shift(-1).isna()
    starts = pd.DataFrame(
        {"x_utc": grid["timestamp_utc"], "price_eur_mwh": price, "order": 1}
    )
    ends = pd.DataFrame(
        {
            "x_utc": grid.loc[run_end, "period_end_utc"],
            "price_eur_mwh": price[run_end],
            "order": 0,
        }
    )
    # At a shared x the run's end point comes before the gap's NaN start.
    points = pd.concat([starts, ends]).sort_values(["x_utc", "order"], kind="stable")
    return points.drop(columns="order").reset_index(drop=True)


def to_display(ts: pd.Series) -> pd.Series:
    """UTC instants as naive Europe/Berlin wall time, for the chart axis.

    Trap: on the autumn clock change 02:00-03:00 occurs twice, so the line folds back.
    """
    return ts.dt.tz_convert(DISPLAY_TZ).dt.tz_localize(None)


def period_labels(grid: pd.DataFrame) -> pd.Series:
    """'Fri 2026-12-18, 14:15-14:30 CET' per period, in Europe/Berlin."""
    utc = grid["timestamp_utc"]
    start = utc.dt.tz_convert(DISPLAY_TZ)
    end = grid["period_end_utc"].dt.tz_convert(DISPLAY_TZ)
    # strftime with %a, %b or %Z runs per row in Python: seconds for the full range.
    summer = start.dt.tz_localize(None) - utc.dt.tz_localize(None) == pd.Timedelta(
        hours=2
    )
    zone = summer.map({True: "CEST", False: "CET"})
    return (
        start.dt.day_name().str[:3]
        + " "
        + start.dt.strftime("%Y-%m-%d, %H:%M")
        + "-"
        + end.dt.strftime("%H:%M")
        + " "
        + zone
    )


def summary_line(grid: pd.DataFrame) -> str:
    """Mean, min and max with their periods, and the count of missing periods."""
    price = grid["price_eur_mwh"]
    if price.isna().all():
        return "No prices stored in this range."
    i_min, i_max = price.idxmin(), price.idxmax()
    labels = period_labels(grid.loc[[i_min, i_max]])
    parts = [
        f"Mean **{price.mean():.2f}** €/MWh",
        f"min **{price[i_min]:.2f}** ({labels[i_min]})",
        f"max **{price[i_max]:.2f}** ({labels[i_max]})",
    ]
    missing = int(price.isna().sum())
    if missing:
        plural = "" if missing == 1 else "s"
        parts.append(f"{missing} period{plural} missing at ENTSO-E")
    return " · ".join(parts)


def price_figure(grid: pd.DataFrame) -> go.Figure:
    """Step line of the prices in `grid`, Berlin time on the x-axis."""
    line = step_points(grid)
    present = grid[grid["price_eur_mwh"].notna()]
    midpoints = (
        present["timestamp_utc"]
        + (present["period_end_utc"] - present["timestamp_utc"]) / 2
    )
    fig = go.Figure()
    # WebGL (Scattergl): SVG gets sluggish beyond ~10k points; "All" has ~80k.
    fig.add_trace(
        go.Scattergl(
            x=to_display(line["x_utc"]),
            y=line["price_eur_mwh"],
            mode="lines",
            line={"shape": "hv", "width": 2, "color": SERIES},
            connectgaps=False,
            hoverinfo="skip",
            name="Day-ahead price",
        )
    )
    # Hover on period midpoints: the nearest one is the period under the cursor.
    fig.add_trace(
        go.Scattergl(
            x=to_display(midpoints),
            y=present["price_eur_mwh"],
            mode="markers",
            marker={"size": 8, "opacity": 0, "color": SERIES},
            customdata=period_labels(present),
            hovertemplate="<b>%{y:.2f} €/MWh</b><br>%{customdata}<extra></extra>",
            name="Day-ahead price",
        )
    )
    fig.add_hline(y=0, line={"color": AXIS, "width": 1})
    fig.update_layout(
        showlegend=False,
        height=460,
        margin={"l": 0, "r": 0, "t": 8, "b": 0},
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"color": INK_SECONDARY},
        hovermode="x",
        hoverlabel={"bgcolor": "white", "font": {"color": "#191919"}},
    )
    fig.update_xaxes(
        title="Delivery time (Europe/Berlin)",
        gridcolor=GRID,
        linecolor=AXIS,
        showspikes=True,
        spikemode="across",
        spikethickness=1,
        spikecolor=AXIS,
        spikedash="solid",
    )
    fig.update_yaxes(title="€/MWh", gridcolor=GRID, zeroline=False, linecolor=AXIS)
    return fig


def table_view(grid: pd.DataFrame) -> pd.DataFrame:
    """The plotted rows as a table; missing periods keep an empty price."""
    return pd.DataFrame(
        {
            "start (Europe/Berlin)": grid["timestamp_utc"].dt.tz_convert(DISPLAY_TZ),
            "start (UTC)": grid["timestamp_utc"],
            "price (€/MWh)": grid["price_eur_mwh"],
        }
    )


@st.cache_data(ttl=60, show_spinner=False)
def _last_period_start(path: str) -> datetime | None:
    with storage.connect(path, read_only=True) as con:
        row = con.execute("SELECT max(timestamp_utc) FROM day_ahead_prices").fetchone()
    return None if row is None else row[0]


@st.cache_data(ttl=60, show_spinner=False)
def _load(path: str, start: datetime, end: datetime) -> pd.DataFrame:
    with storage.connect(path, read_only=True) as con:
        return storage.load_prices(con, start, end)


def _range_controls(last_day: date) -> tuple[date, date]:
    preset_col, dates_col, _ = st.columns([3, 3, 4], vertical_alignment="center")
    preset = preset_col.segmented_control(
        "Range",
        [*PRESETS, CUSTOM],
        default="7 days",
        label_visibility="collapsed",
    )
    if preset is None:  # clicking the selected option deselects it
        preset = "7 days"
    if preset != CUSTOM:
        first, last = preset_range(preset, last_day)
        dates_col.markdown(f"{first:%a %d %b %Y} to {last:%a %d %b %Y}")
        return first, last
    picked = dates_col.date_input(
        "Delivery days",
        value=preset_range("7 days", last_day),
        min_value=FIRST_DAY,
        max_value=last_day,
        format="YYYY-MM-DD",
        label_visibility="collapsed",
    )
    days = [d for d in (picked if isinstance(picked, tuple) else (picked,)) if d]
    if not days:
        return preset_range("7 days", last_day)
    return days[0], days[-1]  # one date while the second is being picked


def main() -> None:
    """The Streamlit page."""
    st.set_page_config(page_title="DE-LU day-ahead prices", layout="wide")
    st.title("DE-LU day-ahead prices")
    path = str(storage.DB_PATH)
    if not Path(path).exists():
        st.info(f"No database yet. Fetch prices first: `{UPDATE_COMMAND}`")
        return
    try:
        last_start = _last_period_start(path)
        if last_start is None:
            st.info(f"The database has no prices yet. Run `{UPDATE_COMMAND}`")
            return
        data_end = last_start + QUARTER_HOUR
        last_label = period_labels(
            pd.DataFrame(
                {
                    "timestamp_utc": pd.Series([last_start]),
                    "period_end_utc": pd.Series([data_end]),
                }
            )
        )[0]
        st.caption(
            "15-minute prices from the ENTSO-E Transparency Platform · "
            f"times in Europe/Berlin · data up to {last_label}"
        )
        first_day, last_day = _range_controls(delivery_day(last_start))
        start, _ = delivery_day_bounds(first_day)
        _, end = delivery_day_bounds(last_day)
        end = min(end, data_end)  # unpublished periods are not "missing"
        grid = price_grid(_load(path, start, end), start, end)
    except duckdb.IOException:
        st.warning("The database is busy, probably with an update. Reload in a moment.")
        return

    st.markdown(summary_line(grid))
    st.plotly_chart(price_figure(grid), width="stretch")
    with st.expander("Data"):
        table = table_view(grid)
        st.dataframe(table, hide_index=True, width="stretch")
        st.download_button(
            "Download CSV",
            lambda: table.to_csv(index=False).encode(),  # built only on click
            file_name=f"de-lu-day-ahead_{first_day}_{last_day}.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    main()
