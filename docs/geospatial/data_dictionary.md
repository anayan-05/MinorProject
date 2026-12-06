# PathPilot Geospatial Data Dictionary

## Conventions
- **CRS**: `EPSG:4326` (WGS 84) for exported geometries and `[longitude, latitude]` coordinates; `EPSG:32645` (UTM Zone 45N) for metric lengths, buffers, and raster sampling.
- **Units**: Distances in `metres`, durations in `seconds`, radiance in `nW/(cm² sr)`, crime rates per `100,000` (`1 Lakh`) 2011 Census population.
- **Timestamps**: ISO 8601 with explicit timezone (`+05:30` or `Z`).
- **Missing Values**: Represented explicitly as `null` or `"unknown"`, never silently `0`.

## Datasets & Fields

### 1. Road-Segment Features (`data/processed/geospatial/road_segment_features.geojson`)
- `segment_id` (`string`): Deterministic ID `{osm_type}:{osm_id}:{part_index}`.
- `osm_id` (`int`), `osm_type` (`string`), `length_m` (`float`, `EPSG:32645`).
- Preserved OSM tags (`string | bool | null`): `highway`, `name`, `lit`, `surface`, `sidewalk`, `foot`, `oneway`, `bridge`, `tunnel`.
- Completeness: `has_lit_tag`, `has_surface_tag`, `has_sidewalk_tag` (`bool`), `missing_osm_tag_count` (`int`), `boundary_edge_caveat` (`bool`).
- Nearby POIs (`200 m` buffer): `poi_count_{police,hospital,clinic,pharmacy,restaurant,shop,bus_stop,metro_station}`, `poi_count_total`, `poi_open_count`, `poi_closed_count`, `poi_unknown_count`, `poi_hours_coverage_ratio` (`float | null`).
- Connectivity (`1.0 m` endpoint snap): `start_node_degree`, `end_node_degree`, `min_endpoint_degree`, `max_endpoint_degree`, `is_dead_end`, `adjacent_segment_count`.
- VIIRS (`2025`, `450 m` pixels): `viirs_month` (`YYYY-MM`), `viirs_radiance_mean`, `viirs_radiance_min`, `viirs_radiance_max` (`float | null`), `viirs_valid_pixel_count` (`int`), `viirs_has_valid_data` (`bool`).

### 2. Provisional Safety Scores (`data/processed/geospatial/road_segment_safety_scores.geojson`)
- `segment_id` (`string`), `score` (`float | null`, `0–100`), `interpretation` (`insufficient_evidence | lower_concern | moderate_concern | higher_concern`), `evidence_coverage` (`float`, `0–1`), `uncertainty_level` (`low | moderate | high`), `schema_version` (`1.0.0`).
- Nested JSON blocks (`components_json`, `evidence_coverage_json`, `uncertainty_json`, `source_timestamps_json`, `nlp_aspects_json`).

### 3. City-Level Crime Context (`data/geospatial/crime/`)
- Stored only in companion metadata (`spatial_granularity = "metropolitan_city"`), never on individual road segments.
