# PathPilot Location ID Registry

## Identifier Strategy
All identifiers are deterministic functions of OpenStreetMap identity and geometry part index (`geospatial/contracts/identifiers.py`), ensuring reproducibility across repeated pipeline runs.

| Identifier | Pattern | Example | Purpose |
|---|---|---|---|
| `segment_id` | `{osm_type}:{osm_id}:{part_index}` | `way:397796148:0` | Primary key in `road_segment_features.geojson` and `road_segment_safety_scores.geojson`. |
| `location_id` | `kolkata_seg_{osm_type}_{osm_id}_{part_index}` | `kolkata_seg_way_397796148_0` | URL-safe location identifier for Mobile UI and Anayan's NLP `/api/v1/reviews/analyse` (`location_id`). |
| `corridor_id` | `kolkata_cor_{slug(name)}` or `kolkata_cor_unnamed_{osm_type}_{osm_id}` | `kolkata_cor_park_street` | Groups segments sharing a named street corridor for Navigation routing/aggregation without inventing street names. |

## Stability Guarantees
- Segment IDs depend only on `(osm_type, osm_id, part_index)` and never on row order or runtime UUIDs.
- Unnamed roads receive `kolkata_cor_unnamed_{osm_type}_{osm_id}` rather than synthetic names.
