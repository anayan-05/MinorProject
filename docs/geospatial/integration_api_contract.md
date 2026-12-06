# PathPilot Geospatial Integration API Contract (`v1.0.0`)

## Overview
Defines versioned UTF-8 JSON response contracts for **Navigation (Ayushman)** and **Mobile (Deep)**, aligned with **NLP (`ml/nlp/labels.py`, `docs/nlp/api_contract.md`, Anayan)**.

## 1. Navigation Contract (`geospatial/contracts/schemas/navigation_segment.schema.json`)
- **Required fields**: `schema_version` (`"1.0.0"`), `segment_id`, `location_id`, `corridor_id`, `coordinates_wgs84` (`[lon, lat]`), `geometry` (`LineString` | `MultiLineString`), `length_m`, `score` (`0–100 | null`), `interpretation`, `components`, `evidence_coverage`, `uncertainty`, `source_timestamps`, `nlp_aspects`, `limitations`.

### Example Navigation Payload
```json
{
  "schema_version": "1.0.0",
  "segment_id": "way:397796148:0",
  "location_id": "kolkata_seg_way_397796148_0",
  "corridor_id": "kolkata_cor_park_street",
  "coordinates_wgs84": [88.351, 22.55],
  "geometry": { "type": "LineString", "coordinates": [[88.35, 22.55], [88.352, 22.55]] },
  "length_m": 205.5,
  "score": 82.4,
  "interpretation": "lower_concern",
  "components": { "values": { "osm_lighting": 1.0 }, "explanations": { "osm_lighting": "..." } },
  "evidence_coverage": { "ratio": 1.0, "available_weight": 1.0, "missing_components": [] },
  "uncertainty": { "level": "low", "reasons": [], "boundary_edge_caveat": false, "missing_osm_tag_count": 0 },
  "source_timestamps": { "eta_asia_kolkata": "2025-12-06T20:00:00+05:30", "viirs_year": 2025, "viirs_month": 12 },
  "nlp_aspects": { "lighting": { "sentiment": "unknown", "confidence": null, "is_subjective_perception": true, "is_verified_ground_truth": false } },
  "limitations": ["Provisional spatial-evidence score only; no empirically calibrated road-level safety ground truth exists."]
}
```

## 2. Mobile Contract (`geospatial/contracts/schemas/mobile_location.schema.json`)
- **Required fields**: `schema_version` (`"1.0.0"`), `location_id`, `coordinates_wgs84` (`[lon, lat]`), `score`, `interpretation`, `component_summary`, `evidence_coverage`, `uncertainty_level`, `evaluated_at` (ISO 8601 + tz), `scoring_version`, `nlp_aspects`, `limitations`.

## 3. NLP Integration Rules
- All `8` canonical aspects from `ml/nlp/labels.py` (`lighting`, `crowd_activity`, `police_presence`, `transport_access`, `road_condition`, `isolation`, `commercial_activity`, `general_environment`) are preserved with `is_subjective_perception: true` and `is_verified_ground_truth: false`.
- Missing NLP observations remain `"sentiment": "unknown"`, `"confidence": null`.
