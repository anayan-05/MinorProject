"""Tests for deterministic OSM opening_hours evaluation at route ETA."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from navigation.config import DEFAULT_POIS_GEOJSON
from navigation.opening_hours import evaluate_opening_hours

IST = ZoneInfo("Asia/Kolkata")


def test_missing_and_unparseable_always_unknown() -> None:
    t = dt.datetime(2026, 12, 6, 14, 0, tzinfo=IST)
    for raw in [None, "", "   ", "by appointment", "sunset-sunrise", "Mo-Su 10:00-10:00"]:
        res = evaluate_opening_hours(raw, at_time=t)
        assert res.status == "unknown", f"Expected unknown for {raw!r}, got {res.status}"


def test_24_7_always_reported_open() -> None:
    for hour in [0, 3, 12, 23]:
        t = dt.datetime(2026, 12, 6, hour, 30, tzinfo=IST)
        assert evaluate_opening_hours("24/7", at_time=t).status == "reported_open"
        assert evaluate_opening_hours("Mo-Su 00:00-24:00", at_time=t).status == "reported_open"


def test_eta_opening_boundary_transitions() -> None:
    # 2026-12-07 is a Monday
    oh = "Mo-Sa 09:00-22:00"
    before_open = dt.datetime(2026, 12, 7, 8, 59, tzinfo=IST)
    at_open = dt.datetime(2026, 12, 7, 9, 0, tzinfo=IST)
    before_close = dt.datetime(2026, 12, 7, 21, 59, tzinfo=IST)
    at_close = dt.datetime(2026, 12, 7, 22, 0, tzinfo=IST)
    sunday = dt.datetime(2026, 12, 6, 14, 0, tzinfo=IST)

    assert evaluate_opening_hours(oh, before_open).status == "reported_closed"
    assert evaluate_opening_hours(oh, at_open).status == "reported_open"
    assert evaluate_opening_hours(oh, before_close).status == "reported_open"
    assert evaluate_opening_hours(oh, at_close).status == "reported_closed"
    assert evaluate_opening_hours(oh, sunday).status == "reported_closed"


def test_overnight_and_wrap_around_weekday_rules() -> None:
    # Sunday overnight 09:00-01:30 spills into Monday 00:45 IST
    oh_overnight = "Mo-Sa 09:00-20:00; Su 09:00-01:30"
    mon_early = dt.datetime(2026, 12, 7, 0, 45, tzinfo=IST)
    mon_after = dt.datetime(2026, 12, 7, 2, 0, tzinfo=IST)
    assert evaluate_opening_hours(oh_overnight, mon_early).status == "reported_open"
    assert evaluate_opening_hours(oh_overnight, mon_after).status == "reported_closed"

    # Wrap-around weekday range + explicit day off override
    oh_wrap = "Th-Tu 07:00-23:00; We off"
    thu = dt.datetime(2026, 12, 10, 12, 0, tzinfo=IST)
    wed = dt.datetime(2026, 12, 9, 12, 0, tzinfo=IST)
    assert evaluate_opening_hours(oh_wrap, thu).status == "reported_open"
    assert evaluate_opening_hours(oh_wrap, wed).status == "reported_closed"


def test_all_real_kolkata_osm_opening_hours_parse_cleanly() -> None:
    assert Path(DEFAULT_POIS_GEOJSON).is_file()
    raw = json.loads(DEFAULT_POIS_GEOJSON.read_text(encoding="utf-8"))
    unique_oh = sorted(
        {
            f["properties"]["opening_hours"]
            for f in raw["features"]
            if f["properties"].get("opening_hours")
        }
    )
    t = dt.datetime(2026, 12, 6, 14, 0, tzinfo=IST)
    unknowns = [s for s in unique_oh if evaluate_opening_hours(s, t).status == "unknown"]
    # Only the genuinely ambiguous 'Mo-Su 10:00-10:00' entry should remain unknown
    assert unknowns == ["Mo-Su 10:00-10:00"]
