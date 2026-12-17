"""Tests for ingest, on synthetic ENTSO-E answers (structure as in the real A44 XML)."""

from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
import requests
from entsoe import EntsoePandasClient
from entsoe.exceptions import NoMatchingDataError

from de_power_forecast.ingest import (
    PriceDataError,
    check_prices,
    expected_timestamps,
    fetch_day_ahead_prices,
    missing_periods,
)

DE_LU = "10Y1001A1001A82H"
NO_DATA = """<?xml version="1.0" encoding="UTF-8"?>
<Acknowledgement_MarketDocument xmlns="urn:iec62325.351:tc57wg16:451-1:acknowledgementdocument:7:0">
  <Reason><code>999</code><text>No matching data found for Data item Energy Prices.</text></Reason>
</Acknowledgement_MarketDocument>"""


def utc(y: int, m: int, d: int, h: int = 0, mi: int = 0) -> datetime:
    return datetime(y, m, d, h, mi, tzinfo=UTC)


def iso(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%dT%H:%MZ")


def period(start: datetime, minutes: int, prices: list[float | None]) -> str:
    """One TimeSeries with one Period; None leaves the position out (A03 repeat)."""
    end = start + timedelta(minutes=minutes * len(prices))
    points = "".join(
        f"<Point><position>{i}</position><price.amount>{p}</price.amount></Point>"
        for i, p in enumerate(prices, start=1)
        if p is not None
    )
    return f"""
  <TimeSeries>
    <mRID>1</mRID>
    <auction.type>A01</auction.type>
    <businessType>A62</businessType>
    <in_Domain.mRID codingScheme="A01">{DE_LU}</in_Domain.mRID>
    <out_Domain.mRID codingScheme="A01">{DE_LU}</out_Domain.mRID>
    <contract_MarketAgreement.type>A01</contract_MarketAgreement.type>
    <currency_Unit.name>EUR</currency_Unit.name>
    <price_Measure_Unit.name>MWH</price_Measure_Unit.name>
    <classificationSequence_AttributeInstanceComponent.position>1</classificationSequence_AttributeInstanceComponent.position>
    <curveType>A03</curveType>
    <Period>
      <timeInterval><start>{iso(start)}</start><end>{iso(end)}</end></timeInterval>
      <resolution>PT{minutes}M</resolution>
      {points}
    </Period>
  </TimeSeries>"""


def document(*periods: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Publication_MarketDocument xmlns="urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3">
  <mRID>synthetic</mRID>
  <revisionNumber>1</revisionNumber>
  <type>A44</type>
  {"".join(periods)}
</Publication_MarketDocument>"""


def prices(n: int) -> list[float | None]:
    return [round(40 + 0.25 * i, 2) for i in range(n)]


@pytest.fixture
def client_for(monkeypatch: pytest.MonkeyPatch):
    """Client whose HTTP session answers with `xml` instead of calling ENTSO-E."""

    def make(xml: str) -> EntsoePandasClient:
        session = requests.Session()

        def fake_get(url: str, params: dict, **kwargs: object) -> requests.Response:
            # entsoe-py pages with `offset` until the server reports no more data.
            body = xml if params["offset"] == 0 else NO_DATA
            response = requests.Response()
            response.status_code = 200
            response.headers["content-type"] = "application/xml"
            response._content = body.encode()
            response.encoding = "utf-8"
            return response

        monkeypatch.setattr(session, "get", fake_get)
        return EntsoePandasClient(api_key="synthetic", session=session, retry_count=1)

    return make


@pytest.mark.parametrize(
    ("start", "end", "rows"),
    [
        (utc(2026, 12, 12, 23), utc(2026, 12, 13, 23), 96),
        (utc(2026, 3, 28, 23), utc(2026, 3, 29, 22), 92),
        (utc(2026, 10, 24, 22), utc(2026, 10, 25, 23), 100),
    ],
    ids=["normal", "spring-forward", "fall-back"],
)
def test_one_delivery_day(
    client_for, start: datetime, end: datetime, rows: int
) -> None:
    client = client_for(document(period(start, 15, prices(rows))))
    table = fetch_day_ahead_prices(client, start, end)
    assert len(table) == rows
    assert list(table.columns) == [
        "timestamp_utc",
        "price_eur_mwh",
        "resolution_minutes",
    ]
    assert table["timestamp_utc"].iloc[0] == start
    assert str(table["timestamp_utc"].dt.tz) == "UTC"
    assert (table["resolution_minutes"] == 15).all()


def test_left_out_position_repeats_previous_price(client_for) -> None:
    day = prices(96)
    day[10] = None
    start, end = utc(2026, 12, 12, 23), utc(2026, 12, 13, 23)
    table = fetch_day_ahead_prices(
        client_for(document(period(start, 15, day))), start, end
    )
    assert table["price_eur_mwh"].iloc[10] == day[9]


def test_negative_prices_survive(client_for) -> None:
    day = prices(96)
    day[50] = -12.5
    start, end = utc(2026, 12, 12, 23), utc(2026, 12, 13, 23)
    table = fetch_day_ahead_prices(
        client_for(document(period(start, 15, day))), start, end
    )
    assert table["price_eur_mwh"].iloc[50] == -12.5


def test_end_is_exclusive(client_for) -> None:
    start, end = utc(2026, 12, 12, 23), utc(2026, 12, 13, 23)
    xml = document(period(start, 15, prices(96)), period(end, 15, prices(96)))
    table = fetch_day_ahead_prices(client_for(xml), start, end)
    assert table["timestamp_utc"].max() == end - timedelta(minutes=15)


def test_quarter_hour_golive(client_for) -> None:
    sep30, oct1, oct2 = utc(2025, 9, 29, 22), utc(2025, 9, 30, 22), utc(2025, 10, 1, 22)
    xml = document(period(sep30, 60, prices(24)), period(oct1, 15, prices(96)))
    table = fetch_day_ahead_prices(client_for(xml), sep30, oct2)
    assert len(table) == 24 + 96
    assert table["resolution_minutes"].value_counts().to_dict() == {15: 96, 60: 24}
    first_quarter = table.loc[table["resolution_minutes"] == 15, "timestamp_utc"].min()
    assert first_quarter == oct1


def test_missing_period_is_left_out_and_reported(client_for) -> None:
    start, end = utc(2026, 12, 12, 23), utc(2026, 12, 13, 23)
    xml = document(period(start, 15, prices(95)))
    table = fetch_day_ahead_prices(client_for(xml), start, end)
    assert len(table) == 95
    assert list(missing_periods(table, start, end)) == [utc(2026, 12, 13, 22, 45)]


def test_missing_day_between_two_days(client_for) -> None:
    # As ENTSO-E answered for delivery day 21 Nov 2026: neighbours present, day absent.
    day1, day2, day3 = (
        utc(2026, 11, 19, 23),
        utc(2026, 11, 20, 23),
        utc(2026, 11, 21, 23),
    )
    xml = document(period(day1, 15, prices(96)), period(day3, 15, prices(96)))
    table = fetch_day_ahead_prices(client_for(xml), day1, day3 + timedelta(days=1))
    assert len(table) == 192
    missing = missing_periods(table, day1, day3 + timedelta(days=1))
    assert len(missing) == 96
    assert missing[0] == day2
    assert missing[-1] == day3 - timedelta(minutes=15)


def test_complete_day_has_no_missing_periods(client_for) -> None:
    start, end = utc(2026, 12, 12, 23), utc(2026, 12, 13, 23)
    table = fetch_day_ahead_prices(
        client_for(document(period(start, 15, prices(96)))), start, end
    )
    assert missing_periods(table, start, end).empty


def test_no_data_raises(client_for) -> None:
    start, end = utc(2026, 12, 12, 23), utc(2026, 12, 13, 23)
    with pytest.raises(NoMatchingDataError):
        fetch_day_ahead_prices(client_for(NO_DATA), start, end)


def test_naive_bounds_rejected(client_for) -> None:
    naive = datetime(2026, 12, 13)  # noqa: DTZ001
    with pytest.raises(ValueError, match="naive"):
        fetch_day_ahead_prices(client_for(NO_DATA), naive, utc(2026, 12, 14))


def test_bounds_off_the_grid_rejected(client_for) -> None:
    with pytest.raises(ValueError, match="grid"):
        fetch_day_ahead_prices(
            client_for(NO_DATA), utc(2026, 12, 12, 23, 7), utc(2026, 12, 13, 23)
        )


def test_expected_timestamps_across_golive() -> None:
    grid = expected_timestamps(utc(2025, 9, 30, 20), utc(2025, 9, 30, 23))
    hhmm = ["20:00", "21:00", "22:00", "22:15", "22:30", "22:45"]
    assert list(grid.strftime("%H:%M")) == hhmm


def test_check_prices_rejects_duplicates() -> None:
    ts = utc(2026, 12, 13, 10)
    table = pd.DataFrame(
        {
            "timestamp_utc": pd.DatetimeIndex([ts, ts]),
            "price_eur_mwh": [1.0, 2.0],
            "resolution_minutes": [15, 15],
        }
    )
    with pytest.raises(PriceDataError, match="duplicate"):
        check_prices(table, ts, ts + timedelta(minutes=15))
