"""Provisional, evidence-aware road-segment safety-scoring engine for PathPilot."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd

from ml.nlp.labels import PATHPILOT_ASPECTS

SCORING_SCHEMA_VERSION = "1.0.0"
MIN_EVIDENCE_COVERAGE = 0.25

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FEATURES_PATH = (
    REPO_ROOT / "data" / "processed" / "geospatial" / "road_segment_features.geojson"
)
DEFAULT_FEATURES_META_PATH = (
    REPO_ROOT / "data" / "processed" / "geospatial" / "road_segment_features.metadata.json"
)
DEFAULT_OUTPUT_PATH = (
    REPO_ROOT / "data" / "processed" / "geospatial" / "road_segment_safety_scores.geojson"
)
DEFAULT_OUTPUT_META_PATH = (
    REPO_ROOT / "data" / "processed" / "geospatial" / "road_segment_safety_scores.metadata.json"
)

INTERPRETATION_THRESHOLDS = {
    "min_evidence_coverage": MIN_EVIDENCE_COVERAGE,
    "lower_concern_min": 65.0,
    "moderate_concern_min": 40.0,
}

PAVED_SURFACES = frozenset(
    {
        "paved",
        "asphalt",
        "concrete",
        "concrete:plates",
        "concrete:lanes",
        "paving_stones",
        "sett",
        "cobblestone",
        "metal",
        "wood",
    }
)
UNPAVED_SURFACES = frozenset(
    {"unpaved", "compacted", "fine_gravel", "gravel", "pebblestone", "dirt", "earth", "grass", "mud", "sand", "ground"}
)
SIDEWALK_PRESENT = frozenset({"both", "yes", "left", "right", "separate"})
SIDEWALK_ABSENT = frozenset({"no", "none"})


@dataclass(frozen=True)
class ScoringWeights:
    """Configurable, validated provisional weights summing to 1.0."""

    osm_lighting: float = 0.20
    viirs_ambient_radiance: float = 0.20
    road_condition: float = 0.15
    poi_presence: float = 0.20
    poi_hours_activity: float = 0.15
    network_connectivity: float = 0.10

    def __post_init__(self) -> None:
        vals = self.as_dict()
        for k, v in vals.items():
            if not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0.0:
                raise ValueError(f"Weight '{k}' must be a finite positive number, got {v!r}")
        total = sum(vals.values())
        if not math.isclose(total, 1.0, rel_tol=1e-6, abs_tol=1e-6):
            raise ValueError(f"Scoring weights must sum to 1.0, got {total:.6f}")

    def as_dict(self) -> dict[str, float]:
        return {
            "osm_lighting": float(self.osm_lighting),
            "viirs_ambient_radiance": float(self.viirs_ambient_radiance),
            "road_condition": float(self.road_condition),
            "poi_presence": float(self.poi_presence),
            "poi_hours_activity": float(self.poi_hours_activity),
            "network_connectivity": float(self.network_connectivity),
        }


ALTERNATIVE_WEIGHT_SETS: dict[str, ScoringWeights] = {
    "lighting_heavy": ScoringWeights(0.30, 0.25, 0.10, 0.15, 0.10, 0.10),
    "poi_heavy": ScoringWeights(0.15, 0.15, 0.10, 0.30, 0.20, 0.10),
    "connectivity_heavy": ScoringWeights(0.15, 0.15, 0.15, 0.15, 0.15, 0.25),
    "equal_weights": ScoringWeights(1 / 6, 1 / 6, 1 / 6, 1 / 6, 1 / 6, 1.0 - 5 / 6),
}


def _is_missing(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and math.isnan(val):
        return True
    if pd.isna(val):
        return True
    return str(val).strip() == ""


def _safe_int(val: Any, default: int = 0) -> int:
    return default if _is_missing(val) else int(val)


def _score_osm_lighting(lit_val: Any) -> tuple[float | None, str]:
    if _is_missing(lit_val):
        return None, "OSM lit tag is missing; treated as unknown (not unlit or lit)."
    norm = str(lit_val).strip().lower()
    if norm in ("yes", "24/7", "automatic"):
        return 1.0, f"OSM lit='{norm}' indicates mapped street lighting."
    if norm in ("limited", "interval", "sunset-sunrise"):
        return 0.5, f"OSM lit='{norm}' indicates limited/timed lighting."
    if norm in ("no", "disused"):
        return 0.0, f"OSM lit='{norm}' indicates mapped absence of street lighting."
    return None, f"Unrecognized OSM lit='{norm}'; treated as unknown."


def _score_viirs_radiance(row: MappingLike) -> tuple[float | None, str]:
    has_data = bool(row.get("viirs_has_valid_data", False))
    mean_rad = row.get("viirs_radiance_mean")
    if not has_data or _is_missing(mean_rad):
        return None, "No valid 450 m VIIRS nighttime radiance pixel; preserved as unknown."
    val = max(0.0, float(mean_rad))
    # Log-scaled normalization against 150 nW/(cm^2 sr) urban ceiling
    norm = min(1.0, math.log1p(val) / math.log1p(150.0))
    return round(norm, 4), (
        f"Coarse 450 m VIIRS ambient radiance={val:.2f} nW/(cm^2 sr); "
        "reflects regional brightness, not individual streetlights."
    )


def _score_road_condition(row: MappingLike) -> tuple[float | None, str]:
    surf = row.get("surface")
    sw = row.get("sidewalk")
    parts: list[float] = []
    notes: list[str] = []

    if not _is_missing(surf):
        s_norm = str(surf).strip().lower()
        if s_norm in PAVED_SURFACES:
            parts.append(1.0)
            notes.append(f"surface='{s_norm}' (paved)")
        elif s_norm in UNPAVED_SURFACES:
            parts.append(0.25)
            notes.append(f"surface='{s_norm}' (unpaved/rough)")
        else:
            notes.append(f"surface='{s_norm}' (unclassified)")

    if not _is_missing(sw):
        sw_norm = str(sw).strip().lower()
        if sw_norm in SIDEWALK_PRESENT:
            parts.append(1.0)
            notes.append(f"sidewalk='{sw_norm}'")
        elif sw_norm in SIDEWALK_ABSENT:
            parts.append(0.2)
            notes.append(f"sidewalk='{sw_norm}'")
        else:
            notes.append(f"sidewalk='{sw_norm}' (unclassified)")

    if not parts:
        return None, "OSM surface and sidewalk tags are missing; road condition unknown."
    return round(sum(parts) / len(parts), 4), f"Observed OSM condition tags: {', '.join(notes)}."


def _score_poi_presence(row: MappingLike) -> tuple[float, str]:
    total = _safe_int(row.get("poi_count_total"))
    if total <= 0:
        return 0.0, "Zero mapped OSM POIs within 200 m; sparse mapped activity (may reflect OSM incompleteness)."
    norm = min(1.0, math.log1p(total) / math.log1p(15))
    return round(norm, 4), f"{total} mapped OSM POIs within 200 m (POI count alone does not guarantee safety)."


def _score_poi_hours(row: MappingLike) -> tuple[float | None, str]:
    total = _safe_int(row.get("poi_count_total"))
    open_c = _safe_int(row.get("poi_open_count"))
    closed_c = _safe_int(row.get("poi_closed_count"))
    known = open_c + closed_c
    if total == 0 or known == 0:
        return None, "No nearby POIs have evaluable OSM opening_hours at ETA; treated as unknown."
    ratio_open = open_c / known
    return round(ratio_open, 4), (
        f"{open_c} reported_open vs {closed_c} reported_closed among {known} POIs with known schedules "
        "(volunteered OSM metadata, not live confirmation)."
    )


def _score_connectivity(row: MappingLike) -> tuple[float, str]:
    adj = _safe_int(row.get("adjacent_segment_count"))
    is_dead = False if _is_missing(row.get("is_dead_end")) else bool(row.get("is_dead_end"))
    caveat = False if _is_missing(row.get("boundary_edge_caveat")) else bool(row.get("boundary_edge_caveat"))
    adj_score = min(1.0, adj / 4.0)
    dead_bonus = 0.0 if is_dead else 0.3
    val = round(0.7 * adj_score + dead_bonus, 4)
    msg = (
        f"Weak network-geometry proxy: adjacent_segments={adj}, is_dead_end={is_dead}"
        + (" (near district boundary edge)." if caveat else ".")
    )
    return val, msg


MappingLike = dict[str, Any] | pd.Series


def build_nlp_aspect_block(
    nlp_observations: dict[str, dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Build subjective perception block for all 8 canonical PathPilot NLP aspects."""
    block: dict[str, dict[str, Any]] = {}
    for aspect in PATHPILOT_ASPECTS:
        if nlp_observations and aspect in nlp_observations:
            obs = nlp_observations[aspect]
            block[aspect] = {
                "sentiment": obs.get("sentiment", "unknown"),
                "confidence": obs.get("confidence"),
                "is_subjective_perception": True,
                "is_verified_ground_truth": False,
            }
        else:
            block[aspect] = {
                "sentiment": "unknown",
                "confidence": None,
                "is_subjective_perception": True,
                "is_verified_ground_truth": False,
            }
    return block


def score_segment(
    row: MappingLike,
    weights: ScoringWeights = ScoringWeights(),
    source_timestamps: dict[str, Any] | None = None,
    nlp_observations: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute an explainable, evidence-aware provisional safety score for one road segment."""
    w = weights.as_dict()

    c_lit, e_lit = _score_osm_lighting(row.get("lit"))
    c_viirs, e_viirs = _score_viirs_radiance(row)
    c_cond, e_cond = _score_road_condition(row)
    c_poi, e_poi = _score_poi_presence(row)
    c_hrs, e_hrs = _score_poi_hours(row)
    c_conn, e_conn = _score_connectivity(row)

    comp_scores: dict[str, float | None] = {
        "osm_lighting": c_lit,
        "viirs_ambient_radiance": c_viirs,
        "road_condition": c_cond,
        "poi_presence": c_poi,
        "poi_hours_activity": c_hrs,
        "network_connectivity": c_conn,
    }
    comp_explanations: dict[str, str] = {
        "osm_lighting": e_lit,
        "viirs_ambient_radiance": e_viirs,
        "road_condition": e_cond,
        "poi_presence": e_poi,
        "poi_hours_activity": e_hrs,
        "network_connectivity": e_conn,
    }

    available_weight = sum(w[k] for k, v in comp_scores.items() if v is not None)
    missing_components = [k for k, v in comp_scores.items() if v is None]
    evidence_coverage_val = round(available_weight, 4)

    if available_weight <= 0.0:
        score: float | None = None
        interpretation = "insufficient_evidence"
    else:
        weighted_sum = sum(w[k] * float(v) for k, v in comp_scores.items() if v is not None)
        score = round(100.0 * (weighted_sum / available_weight), 2)
        if evidence_coverage_val < MIN_EVIDENCE_COVERAGE:
            interpretation = "insufficient_evidence"
        elif score >= INTERPRETATION_THRESHOLDS["lower_concern_min"]:
            interpretation = "lower_concern"
        elif score >= INTERPRETATION_THRESHOLDS["moderate_concern_min"]:
            interpretation = "moderate_concern"
        else:
            interpretation = "higher_concern"

    uncertainty_reasons: list[str] = []
    if missing_components:
        uncertainty_reasons.append(f"Missing evidence components: {', '.join(missing_components)}")
    if bool(row.get("boundary_edge_caveat", False)):
        uncertainty_reasons.append("Dead-end endpoint lies near district boundary (clipping artifact possible).")
    if nlp_observations is None:
        uncertainty_reasons.append("No real NLP review observations available; all 8 NLP aspects set to unknown.")

    if evidence_coverage_val < 0.40:
        uncertainty_level = "high"
    elif evidence_coverage_val < 0.75:
        uncertainty_level = "moderate"
    else:
        uncertainty_level = "low"

    return {
        "segment_id": str(row.get("segment_id", "unknown")),
        "score": score,
        "interpretation": interpretation,
        "components": {
            "values": comp_scores,
            "explanations": comp_explanations,
        },
        "evidence_coverage": {
            "ratio": evidence_coverage_val,
            "available_weight": evidence_coverage_val,
            "missing_components": missing_components,
        },
        "uncertainty": {
            "level": uncertainty_level,
            "reasons": uncertainty_reasons,
            "boundary_edge_caveat": False if _is_missing(row.get("boundary_edge_caveat")) else bool(row.get("boundary_edge_caveat")),
            "missing_osm_tag_count": _safe_int(row.get("missing_osm_tag_count")),
        },
        "source_timestamps": source_timestamps or {},
        "nlp_aspects": build_nlp_aspect_block(nlp_observations),
    }


def run_sensitivity_analysis(
    features_df: pd.DataFrame,
    base_weights: ScoringWeights = ScoringWeights(),
    alternative_sets: dict[str, ScoringWeights] = ALTERNATIVE_WEIGHT_SETS,
) -> dict[str, Any]:
    """Compare alternative weight sets against base_weights and report score deltas & label flips."""
    if features_df.empty:
        return {"sample_size": 0, "comparisons": {}}

    base_results = [score_segment(row, weights=base_weights) for _, row in features_df.iterrows()]
    base_scores = [r["score"] for r in base_results]
    base_labels = [r["interpretation"] for r in base_results]

    comparisons: dict[str, Any] = {}
    for name, alt_w in alternative_sets.items():
        alt_results = [score_segment(row, weights=alt_w) for _, row in features_df.iterrows()]
        deltas = [
            abs(a["score"] - b)
            for a, b in zip(alt_results, base_scores)
            if a["score"] is not None and b is not None
        ]
        flips = sum(1 for a, b in zip(alt_results, base_labels) if a["interpretation"] != b)
        comparisons[name] = {
            "weights": alt_w.as_dict(),
            "mean_abs_delta": round(float(np.mean(deltas)), 3) if deltas else None,
            "max_abs_delta": round(float(np.max(deltas)), 3) if deltas else None,
            "label_flip_count": flips,
            "label_flip_rate": round(flips / len(base_results), 4),
        }

    return {"sample_size": len(features_df), "comparisons": comparisons}


def score_road_dataset(
    features_path: Path = DEFAULT_FEATURES_PATH,
    features_meta_path: Path = DEFAULT_FEATURES_META_PATH,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    output_meta_path: Path = DEFAULT_OUTPUT_META_PATH,
    weights: ScoringWeights = ScoringWeights(),
    sensitivity_sample_size: int = 1000,
) -> dict[str, Any]:
    """Score all road segments in road_segment_features.geojson and write GeoJSON + metadata."""
    t0 = time.perf_counter()
    if not features_path.is_file():
        raise FileNotFoundError(f"Features GeoJSON not found: {features_path}")

    gdf = gpd.read_file(features_path)
    feat_meta = (
        json.loads(features_meta_path.read_text(encoding="utf-8"))
        if features_meta_path.is_file()
        else {}
    )
    source_timestamps = {
        "eta_asia_kolkata": feat_meta.get("eta_asia_kolkata"),
        "viirs_year": feat_meta.get("viirs_year"),
        "viirs_month": feat_meta.get("viirs_month"),
        "features_generated_at_utc": feat_meta.get("generated_at_utc"),
    }

    records: list[dict[str, Any]] = []
    for _, row in gdf.iterrows():
        res = score_segment(row, weights=weights, source_timestamps=source_timestamps)
        records.append(
            {
                "segment_id": res["segment_id"],
                "score": res["score"],
                "interpretation": res["interpretation"],
                "evidence_coverage": res["evidence_coverage"]["ratio"],
                "uncertainty_level": res["uncertainty"]["level"],
                "schema_version": SCORING_SCHEMA_VERSION,
                "components_json": json.dumps(res["components"]),
                "evidence_coverage_json": json.dumps(res["evidence_coverage"]),
                "uncertainty_json": json.dumps(res["uncertainty"]),
                "source_timestamps_json": json.dumps(res["source_timestamps"]),
                "nlp_aspects_json": json.dumps(res["nlp_aspects"]),
            }
        )

    out_gdf = gpd.GeoDataFrame(records, geometry=gdf.geometry, crs=gdf.crs)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    out_gdf.to_file(output_path, driver="GeoJSON")

    # Deterministic sensitivity sample
    sample_df = (
        gdf.sample(n=min(sensitivity_sample_size, len(gdf)), random_state=42)
        if len(gdf) > 0
        else gdf
    )
    sensitivity = run_sensitivity_analysis(sample_df, base_weights=weights)

    runtime_sec = round(time.perf_counter() - t0, 3)
    label_counts = out_gdf["interpretation"].value_counts().to_dict()
    metadata = {
        "schema_version": SCORING_SCHEMA_VERSION,
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "runtime_seconds": runtime_sec,
        "feature_count": int(len(out_gdf)),
        "eta_asia_kolkata": feat_meta.get("eta_asia_kolkata"),
        "weights": weights.as_dict(),
        "interpretation_thresholds": INTERPRETATION_THRESHOLDS,
        "interpretation_counts": {k: int(v) for k, v in label_counts.items()},
        "sensitivity_analysis": sensitivity,
        "sources": {
            "road_features": str(features_path),
            "road_features_metadata": str(features_meta_path),
        },
        "limitations": [
            "Provisional heuristic evidence score; no empirical calibration or road-level safety ground truth exists.",
            "Missing data is excluded from weight normalization and lowers evidence_coverage rather than inflating scores.",
            "NCRB metropolitan-city crime statistics are NOT used as segment-level risk inputs.",
            "VIIRS 450 m radiance is coarse ambient brightness, not streetlight availability.",
            "OSM opening_hours are volunteered metadata, not live business confirmation.",
            "All 8 NLP aspects default to unknown unless real subjective review observations are provided.",
        ],
    }
    output_meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return {
        "output_path": output_path,
        "metadata_path": output_meta_path,
        "feature_count": len(out_gdf),
        "interpretation_counts": metadata["interpretation_counts"],
        "sensitivity_analysis": sensitivity,
        "runtime_seconds": runtime_sec,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute provisional road-segment safety scores.")
    parser.add_argument("--features", type=Path, default=DEFAULT_FEATURES_PATH)
    parser.add_argument("--features-meta", type=Path, default=DEFAULT_FEATURES_META_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--output-meta", type=Path, default=DEFAULT_OUTPUT_META_PATH)
    args = parser.parse_args(argv)

    res = score_road_dataset(
        features_path=args.features,
        features_meta_path=args.features_meta,
        output_path=args.output,
        output_meta_path=args.output_meta,
    )
    print(f"Wrote scores   : {res['output_path']} ({res['feature_count']} segments)")
    print(f"Wrote metadata : {res['metadata_path']} ({res['runtime_seconds']}s)")
    print(f"Labels         : {res['interpretation_counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
