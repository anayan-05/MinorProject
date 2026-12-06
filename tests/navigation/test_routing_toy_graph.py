"""Toy-graph and FastAPI contract tests for PathPilot navigation engine."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

import jsonschema
from fastapi.testclient import TestClient

from navigation.api import create_app
from navigation.config import ProfileWeights, RoutingConfig
from navigation.cost_model import run_sensitivity_analysis
from navigation.graph_loader import PoiRecord, RoadNetworkBundle, build_graph_from_road_features
from navigation.router import plan_routes

IST = ZoneInfo("Asia/Kolkata")
CONTRACT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[2] / "docs" / "navigation" / "api_contract.json"
)


def _road_feature(
    osm_id: int,
    coords: List[List[float]],
    highway: str = "residential",
    lit: str | None = None,
    surface: str | None = None,
    sidewalk: str | None = None,
    access: str | None = None,
    foot: str | None = None,
) -> Dict[str, Any]:
    return {
        "type": "Feature",
        "properties": {
            "id": osm_id,
            "osm_type": "way",
            "highway": highway,
            "lit": lit,
            "surface": surface,
            "sidewalk": sidewalk,
            "access": access,
            "foot": foot,
            "name": f"Way {osm_id}",
            "timestamp": 1760000000,
        },
        "geometry": {"type": "LineString", "coordinates": coords},
    }


def _make_three_corridor_toy_bundle(with_evidence: bool = True) -> RoadNetworkBundle:
    """Build a 3-corridor toy network between O=(88.350, 22.550) and D=(88.360, 22.550).

    - Top corridor (fastest): short, dark (lit=no), unpaved path, no amenities.
    - Middle corridor (balanced): medium length, residential, paved, lit=yes, 1 shop with unknown hours.
    - Bottom corridor (safest_estimated): slightly longer, footway/pedestrian, lit=yes,
      sidewalk=both, police + pharmacy + shop open until 22:00 IST.
    """
    O = [88.350, 22.550]
    D = [88.360, 22.550]

    features = [
        # Fastest corridor (~1030 m): O -> (88.355, 22.5505) -> D
        _road_feature(
            1,
            [O, [88.355, 22.5505]],
            highway="residential",
            lit=None if not with_evidence else "no",
            surface=None if not with_evidence else "unpaved",
        ),
        _road_feature(
            2,
            [[88.355, 22.5505], D],
            highway="residential",
            lit=None if not with_evidence else "no",
            surface=None if not with_evidence else "unpaved",
        ),
        # Balanced corridor (~1220 m): O -> (88.352, 22.548) -> (88.358, 22.548) -> D
        _road_feature(
            3,
            [O, [88.352, 22.548]],
            highway="secondary",
            lit=None if not with_evidence else "limited",
            surface=None if not with_evidence else "asphalt",
        ),
        _road_feature(
            4,
            [[88.352, 22.548], [88.358, 22.548]],
            highway="secondary",
            lit=None if not with_evidence else "limited",
            surface=None if not with_evidence else "asphalt",
        ),
        _road_feature(
            5,
            [[88.358, 22.548], D],
            highway="secondary",
            lit=None if not with_evidence else "limited",
            surface=None if not with_evidence else "asphalt",
        ),
        # Safest corridor (~1420 m): O -> (88.352, 22.5465) -> (88.358, 22.5465) -> D
        _road_feature(
            6,
            [O, [88.352, 22.5465]],
            highway="footway" if with_evidence else "residential",
            lit=None if not with_evidence else "yes",
            surface=None if not with_evidence else "paved",
            sidewalk=None if not with_evidence else "both",
        ),
        _road_feature(
            7,
            [[88.352, 22.5465], [88.358, 22.5465]],
            highway="footway" if with_evidence else "residential",
            lit=None if not with_evidence else "yes",
            surface=None if not with_evidence else "paved",
            sidewalk=None if not with_evidence else "both",
        ),
        _road_feature(
            8,
            [[88.358, 22.5465], D],
            highway="footway" if with_evidence else "residential",
            lit=None if not with_evidence else "yes",
            surface=None if not with_evidence else "paved",
            sidewalk=None if not with_evidence else "both",
        ),
    ]

    pois: List[PoiRecord] = []
    if with_evidence:
        pois = [
            PoiRecord(
                poi_id="node:501",
                osm_id=501,
                osm_type="node",
                poi_category="shop",
                name="Midway Store",
                lon=88.355,
                lat=22.548,
                opening_hours=None,  # unknown opening hours
                phone=None,
                operator=None,
                addr_street=None,
                addr_postcode=None,
                website=None,
                timestamp=1760000000,
            ),
            PoiRecord(
                poi_id="node:502",
                osm_id=502,
                osm_type="node",
                poi_category="police",
                name="South Sector Police Outpost",
                lon=88.354,
                lat=22.5465,
                opening_hours="24/7",
                phone="033-22220000",
                operator="Kolkata Police",
                addr_street=None,
                addr_postcode=None,
                website=None,
                timestamp=1760000000,
            ),
            PoiRecord(
                poi_id="node:503",
                osm_id=503,
                osm_type="node",
                poi_category="pharmacy",
                name="Evening Pharmacy",
                lon=88.355,
                lat=22.5465,
                opening_hours="Mo-Su 08:00-22:00",
                phone=None,
                operator=None,
                addr_street=None,
                addr_postcode=None,
                website=None,
                timestamp=1760000000,
            ),
            PoiRecord(
                poi_id="node:504",
                osm_id=504,
                osm_type="node",
                poi_category="shop",
                name="Bright Bakery",
                lon=88.356,
                lat=22.5465,
                opening_hours="Mo-Su 09:00-22:00",
                phone=None,
                operator=None,
                addr_street=None,
                addr_postcode=None,
                website=None,
                timestamp=1760000000,
            ),
        ]

    return build_graph_from_road_features(
        features=features,
        pois=pois,
        poi_attachment_radius_m=150.0,
        roads_metadata={
            "extraction_date_utc": "2026-12-01T12:00:00+00:00",
            "sources": {"osm_pbf": {"osmosis_replication_timestamp_utc": "2026-11-30T21:00:00+00:00"}},
        },
        pois_metadata={
            "extraction_date_utc": "2026-12-01T12:00:00+00:00",
            "sources": {"osm_pbf": {"osmosis_replication_timestamp_utc": "2026-11-30T21:00:00+00:00"}},
        },
    )


def test_disconnected_graph_returns_no_route() -> None:
    # Two disconnected road segments far apart
    features = [
        _road_feature(1, [[88.340, 22.540], [88.342, 22.540]]),
        _road_feature(2, [[88.380, 22.580], [88.382, 22.580]]),
    ]
    bundle = build_graph_from_road_features(features)
    res = plan_routes(bundle, origin=[88.340, 22.540], destination=[88.382, 22.580])
    assert res["status"] == "no_route"
    assert res["routes"] == []
    assert any("No connected pedestrian path" in w for w in res["warnings"])


def test_same_node_snapping_returns_same_node() -> None:
    bundle = _make_three_corridor_toy_bundle()
    res = plan_routes(bundle, origin=[88.350, 22.550], destination=[88.35001, 22.55001])
    assert res["status"] == "same_node"
    assert res["routes"] == []


def test_single_corridor_returns_fewer_than_three_routes() -> None:
    # Two paths that share > 85% of edges -> diversity filter returns only 1 route
    features = [
        _road_feature(1, [[88.350, 22.550], [88.358, 22.550]], lit="yes"),
        _road_feature(2, [[88.358, 22.550], [88.360, 22.550]], lit="yes"),
        _road_feature(3, [[88.358, 22.550], [88.359, 22.551], [88.360, 22.550]], lit="no"),
    ]
    bundle = build_graph_from_road_features(features)
    res = plan_routes(
        bundle,
        origin=[88.350, 22.550],
        destination=[88.360, 22.550],
        config=RoutingConfig(max_edge_overlap_ratio=0.70),
    )
    assert res["status"] == "ok"
    assert len(res["routes"]) == 1
    assert any("Only 1 distinct route(s)" in w for w in res["warnings"])


def test_three_distinct_routes_ranking_and_schema() -> None:
    bundle = _make_three_corridor_toy_bundle(with_evidence=True)
    dep = dt.datetime(2026, 12, 6, 20, 30, tzinfo=IST)
    res = plan_routes(bundle, origin=[88.350, 22.550], destination=[88.360, 22.550], departure_time=dep)

    assert res["status"] == "ok"
    assert len(res["routes"]) == 3
    by_profile = {r["profile"]: r for r in res["routes"]}
    assert set(by_profile.keys()) == {"safest_estimated", "balanced", "fastest"}

    # Fastest has shortest duration; safest_estimated has highest safety score & open amenities
    assert by_profile["fastest"]["duration_s"] < by_profile["safest_estimated"]["duration_s"]
    assert by_profile["safest_estimated"]["estimated_safety_score"] > by_profile["fastest"]["estimated_safety_score"]
    assert by_profile["safest_estimated"]["open_closed_unknown_counts"]["reported_open"] >= 2
    assert by_profile["balanced"]["open_closed_unknown_counts"]["unknown"] >= 1

    # Validate against official JSON schema
    schema = json.loads(CONTRACT_SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.validate(instance=res, schema=schema)


def test_eta_opening_boundary_changes_open_counts_and_score() -> None:
    bundle = _make_three_corridor_toy_bundle(with_evidence=True)
    # 21:00 IST -> pharmacy & shop (08:00/09:00-22:00) are reported_open at ETA
    res_open = plan_routes(
        bundle,
        origin=[88.350, 22.550],
        destination=[88.360, 22.550],
        departure_time=dt.datetime(2026, 12, 6, 21, 0, tzinfo=IST),
    )
    # 22:30 IST -> pharmacy & shop are reported_closed at ETA (only 24/7 police remains open)
    res_closed = plan_routes(
        bundle,
        origin=[88.350, 22.550],
        destination=[88.360, 22.550],
        departure_time=dt.datetime(2026, 12, 6, 22, 30, tzinfo=IST),
    )
    safest_open = next(r for r in res_open["routes"] if r["profile"] == "safest_estimated")
    safest_closed = next(r for r in res_closed["routes"] if r["profile"] == "safest_estimated")

    assert safest_open["open_closed_unknown_counts"]["reported_open"] == 3
    assert safest_closed["open_closed_unknown_counts"]["reported_open"] == 1
    assert safest_closed["open_closed_unknown_counts"]["reported_closed"] == 2
    assert safest_open["estimated_safety_score"] > safest_closed["estimated_safety_score"]


def test_missing_evidence_stays_null_score_and_high_uncertainty() -> None:
    bundle = _make_three_corridor_toy_bundle(with_evidence=False)
    res = plan_routes(bundle, origin=[88.350, 22.550], destination=[88.360, 22.550])
    assert res["status"] == "ok"
    for route in res["routes"]:
        assert route["evidence_coverage"] == 0.0
        assert route["estimated_safety_score"] is None
        assert route["uncertainty"] >= 0.90
        assert route["uncertainty_level"] == "high"
        assert route["estimated_route_risk"] >= 0.55


def test_restricted_access_excluded_unless_foot_override() -> None:
    features = [
        _road_feature(1, [[88.350, 22.550], [88.355, 22.550]], access="military"),
        _road_feature(2, [[88.350, 22.550], [88.352, 22.548]], access="private", foot="yes"),
        _road_feature(3, [[88.352, 22.548], [88.355, 22.550]]),
    ]
    bundle = build_graph_from_road_features(features, exclude_restricted_access=True)
    res = plan_routes(bundle, origin=[88.350, 22.550], destination=[88.355, 22.550])
    assert res["status"] == "ok"
    assert len(res["routes"]) == 1
    # Must detour through [88.352, 22.548] instead of military road
    coords = res["routes"][0]["geometry"]["coordinates"]
    assert any(abs(c[1] - 22.548) < 1e-4 for c in coords)


def test_snap_distance_warning_when_far_from_network() -> None:
    bundle = _make_three_corridor_toy_bundle()
    res = plan_routes(
        bundle,
        origin=[88.300, 22.550],  # ~5 km west of toy graph
        destination=[88.360, 22.550],
        config=RoutingConfig(max_snap_distance_m=500.0),
    )
    assert any("exceeds 500 m threshold" in w for w in res["warnings"])


def test_sensitivity_analysis_across_weights() -> None:
    report = run_sensitivity_analysis(
        distances_m=[1000.0, 1200.0, 1500.0],
        durations_s=[800.0, 950.0, 1200.0],
        risks=[0.80, 0.50, 0.20],
        route_ids=["fast_risky", "mid_bal", "long_safe"],
    )
    by_prof = {row["profile"]: row for row in report}
    assert by_prof["fastest"]["top_route_id"] == "fast_risky"
    assert by_prof["safest_estimated"]["top_route_id"] == "long_safe"


def test_fastapi_navigation_endpoints() -> None:
    bundle = _make_three_corridor_toy_bundle(with_evidence=True)
    app = create_app(bundle=bundle)
    client = TestClient(app)

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["network"]["nodes"] == bundle.graph.number_of_nodes()

    routes_resp = client.post(
        "/api/v1/routes/alternatives",
        json={
            "origin": [88.350, 22.550],
            "destination": [88.360, 22.550],
            "departure_time": "2026-12-06T20:30:00+05:30",
        },
    )
    assert routes_resp.status_code == 200
    assert len(routes_resp.json()["routes"]) == 3

    places_resp = client.get(
        "/api/v1/places/nearby",
        params={"lon": 88.355, "lat": 22.5465, "radius_m": 400, "at_time": "2026-12-06T21:00:00+05:30"},
    )
    assert places_resp.status_code == 200
    assert places_resp.json()["count"] >= 2

    bad_time = client.post(
        "/api/v1/routes/alternatives",
        json={"origin": [88.350, 22.550], "destination": [88.360, 22.550], "departure_time": "not-a-date"},
    )
    assert bad_time.status_code == 422
