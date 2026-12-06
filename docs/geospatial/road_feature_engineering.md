# Road-Segment Spatial Feature Engineering

## Purpose
Generates reproducible, road-segment-level spatial evidence features for Kolkata District (`geospatial.features.road_features`) without computing final safety scores.

## Inputs
- **Pedestrian Roads**: `data/geospatial/osm/kolkata_district_pedestrian_roads.geojson` (`EPSG:4326`, `30,946` features)
- **POIs**: `data/geospatial/osm/kolkata_district_pois.geojson` (`EPSG:4326`, `1,414` features across 8 categories)
- **Boundary**: `data/geospatial/boundaries/kolkata_district_boundary.geojson` (`EPSG:4326`)
- **VIIRS Nighttime Lights**: `data/geospatial/viirs/kolkata_viirs_2025_monthly_radiance.tif` (`EPSG:32645`, `12` monthly bands for `2025`, `450 m` pixels)
- **NCRB Crime Context**: `data/geospatial/crime/kolkata_crimes_against_women_2021_2023.csv` and `kolkata_crime_metadata.json`

## Methodology & Approved Decisions
1. **CRS & Geometry**: Metric lengths, `200 m` POI buffers, `1 m` endpoint snapping, and VIIRS raster sampling use **`EPSG:32645`** (WGS 84 / UTM Zone 45N). Output geometries are exported in **`EPSG:4326`**. Both `LineString` and `MultiLineString` geometries are preserved via deterministic `segment_id` (`{osm_type}:{id}:{part_index}`).
2. **Nearby POIs (`200 m` Uniform Buffer)**: Uses `geopandas.sjoin` (Shapely STRtree spatial index) and deduplicates `(road, poi)` pairs. Opening hours are evaluated once per unique schedule string at the supplied timezone-aware `eta` in `Asia/Kolkata` via `geospatial.osm.opening_hours.evaluate_opening_hours`. Missing/unsupported schedules count as `unknown`; `poi_hours_coverage_ratio` is `null` when `poi_count_total == 0`.
3. **Connectivity Proxies**: Snaps `LineString` and `MultiLineString` endpoints to a `1.0 m` grid to compute `start_node_degree`, `end_node_degree`, `min_endpoint_degree`, `max_endpoint_degree`, `is_dead_end`, and `adjacent_segment_count`. These are network-geometry proxies, not measured pedestrian activity. `boundary_edge_caveat` flags dead ends within `25 m` of the district boundary.
4. **VIIRS Radiance Sampling**: Requires an explicit `viirs_month` (`1`–`12` for `2025`). Samples along each road geometry at `100 m` spacing, deduplicates traversed `450 m` pixels, and aggregates `mean`, `min`, `max`, and `viirs_valid_pixel_count`. Missing pixels remain `null`/`NaN` (never `0`). Coarse `450 m` VIIRS radiance is ambient brightness, not streetlight truth.
5. **City-Level Crime Context**: NCRB statistics (`spatial_granularity = "metropolitan_city"`) are stored only in the companion metadata JSON (`city_crime_context`) and never attached to individual road segments.

## Outputs (`data/processed/geospatial/`)
- `road_segment_features.geojson`
- `road_segment_features.metadata.json`

## How to Run
```powershell
C:\Users\amisa\Downloads\PathPilot_GIS\.venv\Scripts\python.exe -m geospatial.features.road_features --eta 2025-12-06T20:00:00+05:30 --viirs-month 12
C:\Users\amisa\Downloads\PathPilot_GIS\.venv\Scripts\python.exe -m unittest tests/geospatial/test_road_features.py -v
```
