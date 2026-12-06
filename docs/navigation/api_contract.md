# PathPilot Navigation — API Contract

**Schema Version:** `1.0.0`  
**Owner:** Ayushman (`feature/navigation-sos`)  
**Consumers:** Deep (Android App Integration), Amisa (Geospatial Validation)  
**Base Path:** `/api/v1`

---

## 1. Design & Truthfulness Rules
- Format: JSON, UTF-8.
- Coordinates: WGS84 (`EPSG:4326`) in `[longitude, latitude]` order.
- Distances: metres (`distance_m`); Durations: seconds (`duration_s`); Timestamps: ISO 8601 with timezone.
- Explicit unknowns: `null` or `"unknown"`, never silently `0`.
- **No live traffic / no live shop confirmation:** Durations use documented static pedestrian road-class walking speeds. POI opening statuses are evaluated at route ETA from listed OSM `opening_hours` (`reported_open | reported_closed | unknown`).
- **Separate epistemic metrics:** `estimated_safety_score`, `evidence_coverage`, `uncertainty`, and `data_freshness` are always returned separately. Missing evidence increases uncertainty and is never treated as safe.
- **Route count:** Returns up to 3 genuinely distinct routes (`safest_estimated`, `balanced`, `fastest`) filtered by shared-edge overlap; returns fewer than 3 (or 0 with `status="no_route"`) if insufficient distinct feasible paths exist.

---

## 2. `GET /api/v1/health`
Returns readiness, loaded graph node/edge/POI counts, bounds, and OSM extraction timestamps.

---

## 3. `POST /api/v1/routes/alternatives`

### Request Payload
```json
{
  "origin": [88.3516, 22.5535],
  "destination": [88.3639, 22.5320],
  "departure_time": "2026-12-06T20:30:00+05:30",
  "max_edge_overlap_ratio": 0.70,
  "profile_weights": {
    "safest_estimated": { "alpha": 0.10, "beta": 0.15, "gamma": 0.75 }
  },
  "external_segment_evidence": {
    "397796148": { "risk_delta": -0.05 }
  }
}
```
- `departure_time`, `max_edge_overlap_ratio`, `profile_weights`, and `external_segment_evidence` are optional.

### Response Payload (`200 OK`)
- `status`: `"ok" | "no_route" | "same_node"`
- `origin`, `destination`: `requested`, `snapped` `[lon, lat]`, `snap_distance_m`
- `routes`: array of 0..3 route objects, each containing:
  - `route_id`, `profile` (`"safest_estimated" | "balanced" | "fastest"`)
  - `distance_m`, `duration_s`, `eta_iso`
  - `geometry` (GeoJSON `LineString` in `[lon, lat]`)
  - `estimated_safety_score` (`float` in `[0, 1]` or `null` if zero evidence), `estimated_route_risk`
  - `evidence_coverage` (`[0, 1]`), `uncertainty` (`[0, 1]`), `uncertainty_level` (`"low" | "medium" | "high"`)
  - `cost_breakdown`: `alpha`, `beta`, `gamma`, `normalised_distance`, `normalised_time`, `estimated_route_risk`, `total_cost`
  - `score_components`, `amenity_summary`, `open_closed_unknown_counts` (`reported_open`, `reported_closed`, `unknown`)
  - `source_timestamps`, `data_freshness`, `warnings`
- `limitations`: list of explicit epistemic caveats.

---

## 4. `GET /api/v1/places/nearby`
Query params: `lon`, `lat`, `radius_m` (default `500`), `categories` (comma-separated optional), `limit` (default `50`), `at_time` (optional ISO 8601).

Returns nearby mapped OSM POIs sorted by metric distance (`EPSG:32645`), with `opening_status` (`reported_open | reported_closed | unknown`) and explicit `null` when `phone` or `opening_hours_raw` is unmapped.
