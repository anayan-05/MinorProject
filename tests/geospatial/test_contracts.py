"""Unit tests for PathPilot Geospatial Integration Contracts."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString

from geospatial.contracts.identifiers import (
    export_location_id_registry,
    make_corridor_id,
    make_location_id,
    parse_segment_id,
)
from geospatial.contracts.validators import (
    build_mobile_payload,
    build_navigation_payload,
    validate_mobile_payload,
    validate_navigation_payload,
    validate_nlp_compatibility,
)
from geospatial.scoring.safety_score import score_segment
from ml.nlp.labels import PATHPILOT_ASPECTS


def _sample_feature_and_score() -> tuple[dict, dict, LineString]:
    geom = LineString([(88.350, 22.550), (88.352, 22.550)])
    feat = {
        "segment_id": "way:397796148:0",
        "osm_id": 397796148,
        "osm_type": "way",
        "name": "Park Street",
        "length_m": 205.5,
        "lit": "yes",
        "surface": "asphalt",
        "sidewalk": "both",
        "poi_count_total": 5,
        "poi_open_count": 3,
        "poi_closed_count": 1,
        "poi_unknown_count": 1,
        "adjacent_segment_count": 3,
        "is_dead_end": False,
        "boundary_edge_caveat": False,
        "viirs_has_valid_data": True,
        "viirs_radiance_mean": 75.0,
        "missing_osm_tag_count": 0,
    }
    ts = {
        "eta_asia_kolkata": "2025-12-06T20:00:00+05:30",
        "viirs_year": 2025,
        "viirs_month": 12,
    }
    score_res = score_segment(feat, source_timestamps=ts)
    return feat, score_res, geom


class TestContracts(unittest.TestCase):
    def test_deterministic_identifiers(self) -> None:
        self.assertEqual(parse_segment_id("way:397796148:0"), ("way", 397796148, 0))
        self.assertEqual(make_location_id("way:397796148:0"), "kolkata_seg_way_397796148_0")
        self.assertEqual(make_corridor_id("Park Street", "way", 397796148), "kolkata_cor_park_street")
        self.assertEqual(make_corridor_id(None, "way", 397796148), "kolkata_cor_unnamed_way_397796148")
        with self.assertRaises(ValueError):
            parse_segment_id("bad_id")

    def test_valid_navigation_and_mobile_payloads(self) -> None:
        feat, score_res, geom = _sample_feature_and_score()
        nav = build_navigation_payload(feat, score_res, geom)
        mob = build_mobile_payload(score_res, geom)
        validate_navigation_payload(nav)
        validate_mobile_payload(mob)
        self.assertEqual(nav["location_id"], mob["location_id"])
        self.assertEqual(nav["coordinates_wgs84"], [88.35, 22.55])

    def test_missing_score_null_allowed_and_missing_required_rejected(self) -> None:
        feat, score_res, geom = _sample_feature_and_score()
        nav = build_navigation_payload(feat, score_res, geom)
        nav["score"] = None
        nav["interpretation"] = "insufficient_evidence"
        validate_navigation_payload(nav)

        bad_nav = copy.deepcopy(nav)
        del bad_nav["limitations"]
        with self.assertRaises(ValueError):
            validate_navigation_payload(bad_nav)

    def test_swapped_coordinates_and_naive_timestamp_and_bad_version_rejected(self) -> None:
        feat, score_res, geom = _sample_feature_and_score()
        mob = build_mobile_payload(score_res, geom)

        swapped = copy.deepcopy(mob)
        swapped["coordinates_wgs84"] = [22.550, 88.351]  # [lat, lon] swapped
        with self.assertRaises(ValueError):
            validate_mobile_payload(swapped)

        naive_ts = copy.deepcopy(mob)
        naive_ts["evaluated_at"] = "2025-12-06T20:00:00"  # no timezone
        with self.assertRaises(ValueError):
            validate_mobile_payload(naive_ts)

        bad_ver = copy.deepcopy(mob)
        bad_ver["schema_version"] = "9.9.9"
        with self.assertRaises(ValueError):
            validate_mobile_payload(bad_ver)

    def test_nlp_compatibility_enforces_eight_aspects_and_subjectivity(self) -> None:
        _, score_res, _ = _sample_feature_and_score()
        validate_nlp_compatibility(score_res["nlp_aspects"])
        self.assertEqual(set(score_res["nlp_aspects"].keys()), set(PATHPILOT_ASPECTS))

        bad_nlp = copy.deepcopy(score_res["nlp_aspects"])
        bad_nlp["lighting"]["is_verified_ground_truth"] = True
        with self.assertRaises(ValueError):
            validate_nlp_compatibility(bad_nlp)

    def test_export_location_id_registry_deterministic_and_unique(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            roads = gpd.GeoDataFrame(
                {"id": [10, 20], "osm_type": ["way", "way"], "name": ["Park Street", None]},
                geometry=[
                    LineString([(88.35, 22.55), (88.36, 22.55)]),
                    LineString([(88.36, 22.55), (88.37, 22.55)]),
                ],
                crs="EPSG:4326",
            )
            roads_path = tmp_path / "roads.geojson"
            roads.to_file(roads_path, driver="GeoJSON")
            out1 = export_location_id_registry(roads_path, tmp_path / "reg1.csv")
            out2 = export_location_id_registry(roads_path, tmp_path / "reg2.csv")
            self.assertEqual(out1.read_text(encoding="utf-8"), out2.read_text(encoding="utf-8"))
            df = pd.read_csv(out1)
            self.assertEqual(len(df), 2)
            self.assertEqual(list(df["location_id"]), ["kolkata_seg_way_10_0", "kolkata_seg_way_20_0"])
            self.assertEqual(list(df["corridor_id"]), ["kolkata_cor_park_street", "kolkata_cor_unnamed_way_20"])


if __name__ == "__main__":
    unittest.main()
