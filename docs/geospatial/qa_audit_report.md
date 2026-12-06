# PathPilot Geospatial QA Audit Report

> **Snapshot Note:** All metrics below are verified results from the recorded Kolkata District dataset (`road_segment_features.geojson` and `road_segment_safety_scores.geojson`) evaluated at **`2025-12-06T20:00:00+05:30`** (`Asia/Kolkata`) with **`2025-12`** VIIRS radiance. They reflect volunteered OSM metadata and coarse 2025 satellite brightness, **not live street conditions**.

## 1. Road-Segment Feature Dataset (`road_segment_features.geojson`)
- **Total Road Segments**: `30,946` (`30,946` unique `segment_id`s, `0` identity nulls, `100%` valid `EPSG:4326` geometries).
- **Road Length (`EPSG:32645`)**: `min = 0.003 m`, `median = 76.69 m`, `mean = 123.35 m`, `max = 4,209.73 m`.
- **Missing OSM Tag Percentages**:
  - `sidewalk`: `99.82%` missing
  - `lit`: `99.68%` missing
  - `foot`: `99.60%` missing
  - `surface`: `95.08%` missing
  - `name`: `87.08%` missing
- **Nearby POI Associations (`200 m` buffer)**:
  - Total road–POI associations: **`50,208`** across `13,631` segments (`17,315` segments have `0` nearby POIs).
  - By category: `shop` (`16,289`), `bus_stop` (`10,419`), `hospital` (`7,933`), `restaurant` (`7,105`), `clinic` (`3,961`), `pharmacy` (`2,032`), `metro_station` (`1,400`), `police` (`1,069`).
  - By opening-hours status at ETA (`2025-12-06T20:00:00+05:30`): **`4,556`** `reported_open`, **`1,643`** `reported_closed`, **`44,009`** `unknown`.
- **Connectivity Summary (`1.0 m` endpoint snap)**:
  - `min_endpoint_degree`: `min = 1`, `median = 1`, `mean = 1.23`, `max = 4`
  - `max_endpoint_degree`: `min = 1`, `median = 1`, `mean = 1.73`, `max = 6`
  - `adjacent_segment_count`: `min = 0`, `median = 0`, `mean = 0.96`, `max = 8`
  - `is_dead_end == True`: `25,956` segments (`1,008` with `boundary_edge_caveat == True`).
  - **Limitation**: `pyrosm` exports full OSM `way` geometries without splitting at T-junctions; endpoint-only degrees are weak network-geometry proxies, not true junction counts or measured pedestrian activity.
- **VIIRS Coverage (`2025-12`, `450 m` pixels)**:
  - **`30,384`** segments with valid VIIRS data (`mean = 67.07`, `median = 65.39`, `min = 5.52`, `max = 200.35`, `std = 22.59` nW/(cm² sr)); **`562`** border-edge segments with `0` valid pixels (`null`/`NaN`, never `0.0`).
  - Unique `(row, col)` pixel deduplication prevents `100 m` sampling from repeat-counting `450 m` pixels.

## 2. Provisional Safety Scoring (`road_segment_safety_scores.geojson`)
- **Score Bounds**: `[0.0, 98.88]` (`0`–`100` scale); `0` crime columns attached to road segments (`Kolkata Metropolitan City` NCRB aggregate remains in metadata only).
- **Interpretation Label Distribution (`30,946` segments)**:
  - `higher_concern` (`< 40.0`): **`15,007`**
  - `moderate_concern` (`40.0 <= score < 65.0`): **`11,382`**
  - `lower_concern` (`>= 65.0`): **`4,557`**
  - `insufficient_evidence` (`coverage < 0.25`): **`0`**
- **Sensitivity Analysis (`n = 1,000` deterministic sample, `random_state=42`)**:

| Alternative Weight Set | Mean \|Δ\| | Max \|Δ\| | Label Flips | Flip Rate |
|---|---:|---:|---:|---:|
| `lighting_heavy` (`0.30/0.25/0.10/0.15/0.10/0.10`) | `5.857` | `10.00` | `344` | `34.4%` |
| `poi_heavy` (`0.15/0.15/0.10/0.30/0.20/0.10`) | `7.587` | `14.85` | `179` | `17.9%` |
| `connectivity_heavy` (`0.15/0.15/0.15/0.15/0.15/0.25`) | `9.807` | `23.77` | `288` | `28.8%` |
| `equal_weights` (`1/6` each) | `5.087` | `12.50` | `157` | `15.7%` |

- **Evidence Limitations**: Provisional heuristic weights only; no empirically calibrated road-level safety ground truth exists. All `8` NLP aspects default to `"unknown"` (`is_subjective_perception: true`, `is_verified_ground_truth: false`).

## 3. End-to-End Integration Contract Validation
- **`30,946 / 30,946`** Navigation `v1.0.0` payloads and **`30,946 / 30,946`** Mobile `v1.0.0` payloads validated cleanly against JSON Schema rules, WGS84 `[lon, lat]`, and timezone-aware ISO 8601 timestamps.
