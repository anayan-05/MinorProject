# PathPilot Routing Cost Model, Speeds, and Epistemic Assumptions

## 1. Road Graph Construction (`navigation/graph_loader.py`)
- Consumes Amisa's clipped Kolkata District pedestrian network (`data/geospatial/osm/kolkata_district_pedestrian_roads.geojson`) and POIs (`data/geospatial/osm/kolkata_district_pois.geojson`).
- **Intersection Noding:** OSM ways exported by `pyrosm` meet at shared intermediate vertices. We split each `LineString` at every shared vertex (`vertex_counts[pt] > 1`) and compute exact WGS84 geodesic segment lengths (`pyproj.Geod`) so routing traverses real street intersections across Kolkata District.
- **Pedestrian Access:** Edges with `access` in `{no, private, military}` (unless `foot` is `{yes, designated, permissive}`) are excluded by default (`exclude_restricted_access=True`). Standard streets remain bidirectionally walkable.
- **Snapping:** Origins and destinations in `EPSG:4326` `[lon, lat]` are projected to Kolkata UTM Zone 45N (`EPSG:32645`) and snapped via `scipy.spatial.cKDTree`. Distances exceeding `max_snap_distance_m` emit explicit warnings.

## 2. Documented Pedestrian Travel-Time Assumptions
No live traffic feed is claimed. Segment duration is `length_m / speed_mps` using static road-class walking speeds (`navigation/config.py`):
- `pedestrian`: `1.38 m/s`
- `footway`, `living_street`: `1.35 m/s`
- `residential`: `1.32 m/s`
- `service`, `unclassified`: `1.28 m/s`
- `tertiary`: `1.25 m/s`
- `secondary`: `1.20 m/s` (accounts for arterial crossings)
- `primary`: `1.15 m/s`, `trunk`: `1.10 m/s`
- `path`: `1.15 m/s`, `track` / `bridleway`: `1.05 m/s`, `steps`: `0.85 m/s`

## 3. Conceptual Cost & Configurable Profile Weights (`navigation/cost_model.py`)
```
C(route) = alpha * normalised_distance + beta * normalised_time + gamma * estimated_route_risk
```
Default profiles (`DEFAULT_PROFILE_WEIGHTS`):
- `safest_estimated`: `alpha=0.10, beta=0.15, gamma=0.75`
- `balanced`: `alpha=0.25, beta=0.35, gamma=0.40`
- `fastest`: `alpha=0.15, beta=0.80, gamma=0.05`

All weights are configurable per request or via `RoutingConfig`, and `run_sensitivity_analysis()` verifies ranking shifts across weight presets.

## 4. Separation of Score, Coverage, Uncertainty & Freshness (`navigation/evidence.py`)
- Missing OSM tags (`lit`, `sidewalk`, `surface`) and missing/unparseable POI `opening_hours` start from a conservative risk prior (`missing_evidence_risk_prior = 0.62`), ensuring missing evidence is **never** treated as safe.
- `evidence_coverage` measures the length-weighted fraction of 4 evidence dimensions mapped (`lit`, `sidewalk/pedestrian`, `surface`, nearby `POIs`).
- `uncertainty` increases with missing tags and `unknown` POI opening hours.
- `opening_hours` are evaluated at the route segment's estimated arrival time (`Asia/Kolkata`) into `reported_open`, `reported_closed`, or `unknown`.
