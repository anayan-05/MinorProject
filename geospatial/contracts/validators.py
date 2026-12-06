"""Contract builders and strict schema/convention validators for Navigation, Mobile, and NLP."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from shapely.geometry import mapping

from geospatial.contracts.identifiers import (
    CORRIDOR_ID_RE,
    LOCATION_ID_RE,
    SEGMENT_ID_RE,
    make_corridor_id,
    make_location_id,
)
from ml.nlp.labels import PATHPILOT_ASPECTS, POLARITIES

CONTRACT_SCHEMA_VERSION = "1.0.0"
VALID_INTERPRETATIONS = frozenset(
    {"insufficient_evidence", "lower_concern", "moderate_concern", "higher_concern"}
)
VALID_UNCERTAINTY_LEVELS = frozenset({"low", "moderate", "high"})

SCHEMAS_DIR = Path(__file__).resolve().parent / "schemas"

DEFAULT_CONTRACT_LIMITATIONS: list[str] = [
    "Provisional spatial-evidence score only; no empirically calibrated road-level safety ground truth exists.",
    "OSM tags and opening_hours are volunteered metadata, not live confirmation.",
    "VIIRS 450 m radiance is coarse ambient brightness, not streetlight availability.",
    "NCRB crime statistics are city-level aggregates (Kolkata Metropolitan City) and are not disaggregated to segments.",
    "NLP review aspects reflect subjective perceptions, not verified facts.",
]


def load_json_schema(name: str) -> dict[str, Any]:
    """Load a JSON Schema file from geospatial/contracts/schemas/."""
    path = SCHEMAS_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Schema file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _validate_iso8601_tz(ts: Any, field: str) -> None:
    if not isinstance(ts, str) or not ts.strip():
        raise ValueError(f"{field} must be a non-empty ISO 8601 timestamp string.")
    parsed = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone offset: {ts!r}")


def _validate_wgs84_lon_lat(coords: Any, field: str = "coordinates_wgs84") -> None:
    if not isinstance(coords, list) or len(coords) != 2:
        raise ValueError(f"{field} must be [longitude, latitude], got: {coords!r}")
    lon, lat = coords
    if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
        raise ValueError(f"{field} entries must be numbers, got: {coords!r}")
    # Kolkata lies around lon ~88.2-88.5, lat ~22.4-22.7; enforce global WGS84 bounds + catch swapped lat/lon for Kolkata
    if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
        raise ValueError(f"{field} out of WGS84 bounds: {coords!r}")
    if 20.0 <= lon <= 25.0 and 85.0 <= lat <= 92.0:
        raise ValueError(f"{field} appears swapped [lat, lon] instead of [lon, lat]: {coords!r}")


def validate_nlp_compatibility(nlp_aspects: Any) -> None:
    """Validate that NLP aspect blocks preserve all 8 canonical aspects as subjective perception."""
    if not isinstance(nlp_aspects, dict):
        raise ValueError("nlp_aspects must be a dict.")
    missing = [a for a in PATHPILOT_ASPECTS if a not in nlp_aspects]
    if missing:
        raise ValueError(f"nlp_aspects missing canonical aspects: {missing}")

    allowed_sentiments = set(POLARITIES) | {"unknown"}
    for aspect in PATHPILOT_ASPECTS:
        entry = nlp_aspects[aspect]
        if not isinstance(entry, dict):
            raise ValueError(f"nlp_aspects[{aspect!r}] must be a dict.")
        sent = entry.get("sentiment")
        if sent not in allowed_sentiments:
            raise ValueError(f"Invalid sentiment {sent!r} for aspect {aspect!r}")
        if entry.get("is_verified_ground_truth") is not False:
            raise ValueError(f"nlp_aspects[{aspect!r}].is_verified_ground_truth must be False.")
        if entry.get("is_subjective_perception") is not True:
            raise ValueError(f"nlp_aspects[{aspect!r}].is_subjective_perception must be True.")


def validate_navigation_payload(payload: dict[str, Any]) -> None:
    """Validate a Navigation segment JSON payload against schema_version 1.0.0."""
    schema = load_json_schema("navigation_segment.schema.json")
    required = set(schema["required"])
    extra = set(payload.keys()) - set(schema["properties"].keys())
    missing = required - set(payload.keys())
    if missing:
        raise ValueError(f"Navigation payload missing required fields: {sorted(missing)}")
    if extra:
        raise ValueError(f"Navigation payload contains unexpected fields: {sorted(extra)}")
    if payload["schema_version"] != CONTRACT_SCHEMA_VERSION:
        raise ValueError(f"Unsupported schema_version: {payload['schema_version']!r}")
    if not SEGMENT_ID_RE.match(str(payload["segment_id"])):
        raise ValueError(f"Invalid segment_id: {payload['segment_id']!r}")
    if not LOCATION_ID_RE.match(str(payload["location_id"])):
        raise ValueError(f"Invalid location_id: {payload['location_id']!r}")
    if not CORRIDOR_ID_RE.match(str(payload["corridor_id"])):
        raise ValueError(f"Invalid corridor_id: {payload['corridor_id']!r}")

    _validate_wgs84_lon_lat(payload["coordinates_wgs84"])
    geom = payload["geometry"]
    if not isinstance(geom, dict) or geom.get("type") not in ("LineString", "MultiLineString"):
        raise ValueError(f"Invalid geometry type: {geom!r}")
    if not isinstance(payload["length_m"], (int, float)) or payload["length_m"] < 0:
        raise ValueError(f"Invalid length_m: {payload['length_m']!r}")

    score = payload["score"]
    if score is not None and (not isinstance(score, (int, float)) or not (0.0 <= score <= 100.0)):
        raise ValueError(f"score must be null or in [0, 100], got {score!r}")
    if payload["interpretation"] not in VALID_INTERPRETATIONS:
        raise ValueError(f"Invalid interpretation: {payload['interpretation']!r}")

    ts = payload["source_timestamps"]
    if not isinstance(ts, dict) or "eta_asia_kolkata" not in ts:
        raise ValueError("source_timestamps must include 'eta_asia_kolkata'.")
    _validate_iso8601_tz(ts["eta_asia_kolkata"], "source_timestamps.eta_asia_kolkata")

    validate_nlp_compatibility(payload["nlp_aspects"])
    if not isinstance(payload["limitations"], list) or not payload["limitations"]:
        raise ValueError("limitations must be a non-empty list.")


def validate_mobile_payload(payload: dict[str, Any]) -> None:
    """Validate a Mobile location JSON payload against schema_version 1.0.0."""
    schema = load_json_schema("mobile_location.schema.json")
    required = set(schema["required"])
    extra = set(payload.keys()) - set(schema["properties"].keys())
    missing = required - set(payload.keys())
    if missing:
        raise ValueError(f"Mobile payload missing required fields: {sorted(missing)}")
    if extra:
        raise ValueError(f"Mobile payload contains unexpected fields: {sorted(extra)}")
    if payload["schema_version"] != CONTRACT_SCHEMA_VERSION:
        raise ValueError(f"Unsupported schema_version: {payload['schema_version']!r}")
    if not LOCATION_ID_RE.match(str(payload["location_id"])):
        raise ValueError(f"Invalid location_id: {payload['location_id']!r}")

    _validate_wgs84_lon_lat(payload["coordinates_wgs84"])
    score = payload["score"]
    if score is not None and (not isinstance(score, (int, float)) or not (0.0 <= score <= 100.0)):
        raise ValueError(f"score must be null or in [0, 100], got {score!r}")
    if payload["interpretation"] not in VALID_INTERPRETATIONS:
        raise ValueError(f"Invalid interpretation: {payload['interpretation']!r}")
    cov = payload["evidence_coverage"]
    if not isinstance(cov, (int, float)) or not (0.0 <= cov <= 1.0):
        raise ValueError(f"evidence_coverage must be in [0, 1], got {cov!r}")
    if payload["uncertainty_level"] not in VALID_UNCERTAINTY_LEVELS:
        raise ValueError(f"Invalid uncertainty_level: {payload['uncertainty_level']!r}")

    _validate_iso8601_tz(payload["evaluated_at"], "evaluated_at")
    validate_nlp_compatibility(payload["nlp_aspects"])
    if not isinstance(payload["limitations"], list) or not payload["limitations"]:
        raise ValueError("limitations must be a non-empty list.")


def build_navigation_payload(
    feature_row: dict[str, Any],
    score_result: dict[str, Any],
    geometry: Any,
) -> dict[str, Any]:
    """Assemble and validate a Navigation JSON response from feature + score outputs."""
    seg_id = str(score_result["segment_id"])
    rep_pt = geometry.representative_point()
    payload = {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "segment_id": seg_id,
        "location_id": make_location_id(seg_id),
        "corridor_id": make_corridor_id(
            feature_row.get("name"),
            str(feature_row.get("osm_type", "way")),
            feature_row["osm_id"],
        ),
        "coordinates_wgs84": [round(float(rep_pt.x), 6), round(float(rep_pt.y), 6)],
        "geometry": mapping(geometry),
        "length_m": float(feature_row["length_m"]),
        "score": score_result["score"],
        "interpretation": score_result["interpretation"],
        "components": score_result["components"],
        "evidence_coverage": score_result["evidence_coverage"],
        "uncertainty": score_result["uncertainty"],
        "source_timestamps": score_result["source_timestamps"],
        "nlp_aspects": score_result["nlp_aspects"],
        "limitations": list(DEFAULT_CONTRACT_LIMITATIONS),
    }
    validate_navigation_payload(payload)
    return payload


def build_mobile_payload(
    score_result: dict[str, Any],
    geometry: Any,
    scoring_version: str = "1.0.0",
) -> dict[str, Any]:
    """Assemble and validate a Mobile JSON response from a score result."""
    seg_id = str(score_result["segment_id"])
    rep_pt = geometry.representative_point()
    ts = score_result["source_timestamps"].get("eta_asia_kolkata")
    payload = {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "location_id": make_location_id(seg_id),
        "coordinates_wgs84": [round(float(rep_pt.x), 6), round(float(rep_pt.y), 6)],
        "score": score_result["score"],
        "interpretation": score_result["interpretation"],
        "component_summary": score_result["components"]["values"],
        "evidence_coverage": float(score_result["evidence_coverage"]["ratio"]),
        "uncertainty_level": score_result["uncertainty"]["level"],
        "evaluated_at": ts,
        "scoring_version": scoring_version,
        "nlp_aspects": score_result["nlp_aspects"],
        "limitations": list(DEFAULT_CONTRACT_LIMITATIONS),
    }
    validate_mobile_payload(payload)
    return payload
