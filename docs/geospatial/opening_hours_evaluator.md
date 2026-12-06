# OSM `opening_hours` Evaluator

## Purpose
Provides deterministic, conservative schedule evaluation for OpenStreetMap (`opening_hours`) tags on Kolkata District POIs (`data/geospatial/osm/kolkata_district_pois.geojson`, which contains `175` non-null `opening_hours` entries across `100` unique schedules).

> **Important:** OSM `opening_hours` strings are **volunteered community metadata**, not live business confirmation. Every result sets `"is_live_confirmation": false` and `"source": "osm_opening_hours"`.

## API (`geospatial.osm.opening_hours.evaluate_opening_hours`)
- **Inputs**:
  - `opening_hours: str | None` — raw OSM `opening_hours` string (or `None`).
  - `eta: datetime.datetime` — **must be timezone-aware**; naive datetimes raise `ValueError`. All aware ETAs are converted to `Asia/Kolkata` (`IST`, `+05:30`).
- **Output (`dict`)**:
  - `status`: `"reported_open"`, `"reported_closed"`, or `"unknown"`
  - `reason`: concise human-readable explanation
  - `evaluated_at`: ISO 8601 timestamp in `Asia/Kolkata`
  - `source`: `"osm_opening_hours"`
  - `is_live_confirmation`: always `False`

## Supported Syntax
- `24/7` and `Mo-Su 00:00-24:00`
- Bare daily time ranges (`10:00-20:00`, `8:30-22:00`)
- Standard and wrapping weekday ranges (`Mo-Fr`, `Mo-Sa`, `Mo-Su`, `Tu-Su`, `Fr-We`, `We-Mo`, `Sa-Th`, `Th-Tu`)
- Day aliases (`Fri`, `Mo-Fri`, full/3-letter weekday names)
- Comma-separated multiple intervals (`06:00-11:30, 16:30-19:30`)
- Semicolon-separated clauses with OSM override semantics (`Mo-Fr 10:00-19:00; Sa 10:00-18:00`, `Th-Tu 07:00-23:00; We off`)
- Overnight intervals crossing midnight (`Su 09:00-01:30`, including previous-day spillover checks) and midnight-closing `08:00-00:00`
- Trailing `(IST)` annotation normalization (e.g. `10:00 - 19:30 (IST)`)

## Conservative Rules & Unsupported Syntax
- **Missing / blank / malformed**: Returns `"unknown"`, never `"reported_closed"`.
- **Public holidays (`PH`)**: No holiday calendar is configured, so any schedule containing `PH` (e.g. `Mo-Su,PH 10:00-22:00`, `10:00-22:00; PH open`) returns `"unknown"`.
- **Ambiguous zero-length ranges**: Ranges such as `00:00-00:00` or `10:00-10:00` return `"unknown"` rather than assuming 24-hour opening.
- **Boundary semantics**: Opening time is inclusive and closing time is exclusive (`start <= eta < end`).

## Examples
```python
import datetime as dt
from zoneinfo import ZoneInfo
from geospatial.osm.opening_hours import evaluate_opening_hours

eta = dt.datetime(2025, 1, 6, 14, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
evaluate_opening_hours("Mo-Sa 10:00-19:00", eta)
# {'status': 'reported_open', ..., 'source': 'osm_opening_hours', 'is_live_confirmation': False}
```
