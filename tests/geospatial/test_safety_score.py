"""Unit tests for the explainable road-segment safety-scoring engine."""

from __future__ import annotations

import unittest

import pandas as pd

from geospatial.scoring.safety_score import (
    INTERPRETATION_THRESHOLDS,
    ScoringWeights,
    run_sensitivity_analysis,
    score_segment,
)
from ml.nlp.labels import PATHPILOT_ASPECTS


def _full_positive_row() -> dict:
    return {
        "segment_id": "way:1:0",
        "lit": "yes",
        "surface": "asphalt",
        "sidewalk": "both",
        "poi_count_total": 15,
        "poi_open_count": 10,
        "poi_closed_count": 0,
        "poi_unknown_count": 5,
        "adjacent_segment_count": 4,
        "is_dead_end": False,
        "boundary_edge_caveat": False,
        "viirs_has_valid_data": True,
        "viirs_radiance_mean": 150.0,
        "missing_osm_tag_count": 0,
    }


class TestSafetyScore(unittest.TestCase):
    def test_known_evidence_deterministic_and_bounded(self) -> None:
        row = _full_positive_row()
        r1 = score_segment(row)
        r2 = score_segment(row)
        self.assertEqual(r1["score"], r2["score"])
        self.assertEqual(r1["score"], 100.0)
        self.assertEqual(r1["interpretation"], "lower_concern")
        self.assertEqual(r1["evidence_coverage"]["ratio"], 1.0)
        self.assertEqual(r1["uncertainty"]["level"], "low")

    def test_missing_evidence_not_treated_as_safe(self) -> None:
        # Only connectivity + 0 POIs observed -> low score and/or insufficient_evidence
        sparse_row = {
            "segment_id": "way:2:0",
            "lit": None,
            "surface": None,
            "sidewalk": None,
            "poi_count_total": 0,
            "poi_open_count": 0,
            "poi_closed_count": 0,
            "poi_unknown_count": 0,
            "adjacent_segment_count": 0,
            "is_dead_end": True,
            "viirs_has_valid_data": False,
            "viirs_radiance_mean": None,
            "missing_osm_tag_count": 5,
        }
        res = score_segment(sparse_row)
        self.assertEqual(res["score"], 0.0)
        self.assertEqual(res["interpretation"], "higher_concern")
        self.assertLess(res["evidence_coverage"]["ratio"], 0.40)
        self.assertEqual(res["uncertainty"]["level"], "high")
        self.assertIsNone(res["components"]["values"]["osm_lighting"])
        self.assertIsNone(res["components"]["values"]["viirs_ambient_radiance"])

    def test_below_min_coverage_is_insufficient_evidence(self) -> None:
        # Force custom weights where only network_connectivity (0.10 < 0.25) is available
        row = {
            "segment_id": "way:3:0",
            "lit": None,
            "surface": None,
            "sidewalk": None,
            "poi_count_total": 0,
            "poi_open_count": 0,
            "poi_closed_count": 0,
            "poi_unknown_count": 0,
            "adjacent_segment_count": 4,
            "is_dead_end": False,
            "viirs_has_valid_data": False,
            "viirs_radiance_mean": None,
        }
        # With default weights, poi_presence (0.20) + network_connectivity (0.10) = 0.30 >= 0.25.
        # With lighting-heavy weights where poi_presence=0.10 and connectivity=0.10, only 0.20 < 0.25!
        low_cov_weights = ScoringWeights(0.30, 0.25, 0.15, 0.10, 0.10, 0.10)
        res = score_segment(row, weights=low_cov_weights)
        self.assertLess(res["evidence_coverage"]["ratio"], INTERPRETATION_THRESHOLDS["min_evidence_coverage"])
        self.assertEqual(res["interpretation"], "insufficient_evidence")

    def test_unknown_opening_hours_and_zero_pois(self) -> None:
        row = _full_positive_row()
        row["poi_open_count"] = 0
        row["poi_closed_count"] = 0
        row["poi_unknown_count"] = 15
        res = score_segment(row)
        self.assertIsNone(res["components"]["values"]["poi_hours_activity"])
        self.assertIn("poi_hours_activity", res["evidence_coverage"]["missing_components"])

        row_zero = _full_positive_row()
        row_zero["poi_count_total"] = 0
        row_zero["poi_open_count"] = 0
        row_zero["poi_closed_count"] = 0
        row_zero["poi_unknown_count"] = 0
        res_zero = score_segment(row_zero)
        self.assertEqual(res_zero["components"]["values"]["poi_presence"], 0.0)
        self.assertIsNone(res_zero["components"]["values"]["poi_hours_activity"])

    def test_invalid_weights_rejected(self) -> None:
        with self.assertRaises(ValueError):
            ScoringWeights(0.5, 0.5, 0.5, 0.1, 0.1, 0.1)  # sum > 1
        with self.assertRaises(ValueError):
            ScoringWeights(0.0, 0.2, 0.2, 0.2, 0.2, 0.2)  # zero weight
        with self.assertRaises(ValueError):
            ScoringWeights(-0.1, 0.3, 0.2, 0.2, 0.2, 0.2)  # negative weight

    def test_nlp_aspects_missing_and_subjective_present(self) -> None:
        row = _full_positive_row()
        res_missing = score_segment(row)
        self.assertEqual(set(res_missing["nlp_aspects"].keys()), set(PATHPILOT_ASPECTS))
        for asp in PATHPILOT_ASPECTS:
            self.assertEqual(res_missing["nlp_aspects"][asp]["sentiment"], "unknown")
            self.assertFalse(res_missing["nlp_aspects"][asp]["is_verified_ground_truth"])

        obs = {"lighting": {"sentiment": "negative", "confidence": 0.9}}
        res_subj = score_segment(row, nlp_observations=obs)
        self.assertEqual(res_subj["nlp_aspects"]["lighting"]["sentiment"], "negative")
        self.assertTrue(res_subj["nlp_aspects"]["lighting"]["is_subjective_perception"])
        self.assertFalse(res_subj["nlp_aspects"]["lighting"]["is_verified_ground_truth"])
        # Subjective NLP does not alter spatial score
        self.assertEqual(res_subj["score"], res_missing["score"])

    def test_city_crime_not_used_in_segment_score(self) -> None:
        row_a = _full_positive_row()
        row_b = _full_positive_row()
        row_b["ncrb_2023_total_cases"] = 99999  # Ignored if ever passed
        self.assertEqual(score_segment(row_a)["score"], score_segment(row_b)["score"])

    def test_interpretation_thresholds(self) -> None:
        # Moderate concern: lit=no (0.0), viirs=50 (log1p(50)/log1p(150)=0.7837), condition=0.25, poi=0, conn=0
        mid_row = {
            "segment_id": "way:4:0",
            "lit": "no",
            "surface": "gravel",
            "sidewalk": "no",
            "poi_count_total": 3,
            "poi_open_count": 1,
            "poi_closed_count": 1,
            "poi_unknown_count": 1,
            "adjacent_segment_count": 2,
            "is_dead_end": False,
            "viirs_has_valid_data": True,
            "viirs_radiance_mean": 40.0,
        }
        res = score_segment(mid_row)
        self.assertGreaterEqual(res["score"], 40.0)
        self.assertLess(res["score"], 65.0)
        self.assertEqual(res["interpretation"], "moderate_concern")

    def test_sensitivity_analysis(self) -> None:
        df = pd.DataFrame([_full_positive_row(), {"segment_id": "way:5:0", "lit": "no", "poi_count_total": 2, "adjacent_segment_count": 1, "is_dead_end": True, "viirs_has_valid_data": True, "viirs_radiance_mean": 30.0}])
        sens = run_sensitivity_analysis(df)
        self.assertEqual(sens["sample_size"], 2)
        self.assertIn("lighting_heavy", sens["comparisons"])
        self.assertIn("mean_abs_delta", sens["comparisons"]["lighting_heavy"])


if __name__ == "__main__":
    unittest.main()
