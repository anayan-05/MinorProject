"""End-to-end integration tests against Amisa's real Kolkata District OSM datasets."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import jsonschema

from emergency.resources import EmergencyResourceService
from navigation.config import DEFAULT_POIS_GEOJSON, DEFAULT_ROADS_GEOJSON
from navigation.graph_loader import load_kolkata_network
from navigation.router import plan_routes

IST = ZoneInfo("Asia/Kolkata")
CONTRACT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[2] / "docs" / "navigation" / "api_contract.json"
)


def test_kolkata_real_network_routing_and_emergency_lookup() -> None:
    assert DEFAULT_ROADS_GEOJSON.is_file()
    assert DEFAULT_POIS_GEOJSON.is_file()

    bundle = load_kolkata_network()
    assert bundle.graph.number_of_nodes() > 40000
    assert bundle.graph.number_of_edges() > 100000
    assert len(bundle.pois) == 1414

    # Park Street -> Ballygunge Phari
    res = plan_routes(
        bundle,
        origin=[88.3516, 22.5535],
        destination=[88.3639, 22.5320],
        departure_time=dt.datetime(2026, 12, 6, 20, 30, tzinfo=IST),
    )
    assert res["status"] == "ok"
    assert 1 <= len(res["routes"]) <= 3

    schema = json.loads(CONTRACT_SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.validate(instance=res, schema=schema)

    # Emergency lookup near Park Street must find real verified Kolkata police/hospitals + 112/1091
    em_svc = EmergencyResourceService(pois=bundle.pois)
    em_res = em_svc.lookup_emergency_resources(lon=88.3516, lat=22.5535, radius_m=2500.0)
    assert len(em_res["nearby_facilities"]) > 0
    assert any(f["category"] == "police" for f in em_res["nearby_facilities"])
    assert any(h["phone"] == "1091" for h in em_res["official_helplines"])
