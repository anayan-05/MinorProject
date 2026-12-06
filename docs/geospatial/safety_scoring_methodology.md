# Provisional Road-Segment Safety Scoring Methodology

## Overview
`geospatial.scoring.safety_score` computes an **explainable, evidence-aware provisional score (`0–100`)** for each road segment in `data/processed/geospatial/road_segment_features.geojson` (`30,946` segments).

> **Important Disclaimer:** There is **no empirically calibrated road-level safety ground truth** for Kolkata. These scores are transparent spatial-evidence summaries, not validated risk predictions.

## Evidence Dimensions & Provisional Weights
Weights must be positive and sum to `1.0` (`ScoringWeights`):

| Component | Default Weight | Normalization & Missing-Data Rule |
|---|---:|---|
| `osm_lighting` | `0.20` | `lit=yes` → `1.0`, `limited` → `0.5`, `no` → `0.0`; missing → `None` (`unknown`, excluded from normalization) |
| `viirs_ambient_radiance` | `0.20` | `min(1.0, log1p(mean) / log1p(150.0))` from 450 m 2025 VIIRS; `NoData` → `None` (`unknown`). Not streetlight truth. |
| `road_condition` | `0.15` | Mean of observed `surface` (paved `1.0`, unpaved `0.25`) & `sidewalk` (present `1.0`, `no` `0.2`); both missing → `None`. |
| `poi_presence` | `0.20` | `min(1.0, log1p(poi_count_total) / log1p(15))` within `200 m` (`0` POIs → `0.0`). Count alone does not guarantee safety. |
| `poi_hours_activity` | `0.15` | `open / (open + closed)` among POIs with known OSM `opening_hours` at ETA; `0` known → `None`. Not live confirmation. |
| `network_connectivity` | `0.10` | `0.7 * min(1.0, adjacent_segments / 4) + (0.0 if is_dead_end else 0.3)`. Weak geometry proxy only. |

## Score Calculation & Interpretation Thresholds
- `available_weight = sum(weight_k for k where component_k is not None)` (`evidence_coverage`).
- `score = 100 * sum(weight_k * component_k) / available_weight` (or `null` if `available_weight == 0`).
- **Interpretation labels**:
  - `insufficient_evidence`: `score is None` or `evidence_coverage < 0.25`
  - `lower_concern`: `score >= 65.0` (with `evidence_coverage >= 0.25`)
  - `moderate_concern`: `40.0 <= score < 65.0`
  - `higher_concern`: `score < 40.0`

## Strict Separation & Epistemic Safeguards
- **Separate output blocks**: `score`, `components`, `evidence_coverage`, `uncertainty`, `source_timestamps`, and `nlp_aspects` are kept distinct.
- **NCRB Crime Context**: City-level (`Kolkata Metropolitan City`) NCRB data is **never** used as a segment-level scoring input.
- **NLP Aspects (`ml/nlp/labels.py`)**: All 8 canonical aspects (`lighting`, `crowd_activity`, `police_presence`, `transport_access`, `road_condition`, `isolation`, `commercial_activity`, `general_environment`) default to `"unknown"` with `is_subjective_perception: true` and `is_verified_ground_truth: false`.

## How to Run
```powershell
C:\Users\amisa\Downloads\PathPilot_GIS\.venv\Scripts\python.exe -m geospatial.scoring.safety_score
C:\Users\amisa\Downloads\PathPilot_GIS\.venv\Scripts\python.exe -m unittest tests/geospatial/test_safety_score.py -v
```
