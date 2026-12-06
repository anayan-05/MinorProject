"""Reproducible spatial feature engineering for Kolkata pedestrian road segments."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from shapely.geometry import LineString, MultiLineString

from geospatial.osm.opening_hours import KOLKATA_TZ, evaluate_opening_hours

SCHEMA_VERSION = "1.0.0"
METRIC_CRS = "EPSG:32645"
OUTPUT_CRS = "EPSG:4326"

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROADS_PATH = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pedestrian_roads.geojson"
)
DEFAULT_POIS_PATH = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pois.geojson"
)
DEFAULT_BOUNDARY_PATH = (
    REPO_ROOT / "data" / "geospatial" / "boundaries" / "kolkata_district_boundary.geojson"
)
DEFAULT_VIIRS_PATH = (
    REPO_ROOT / "data" / "geospatial" / "viirs" / "kolkata_viirs_2025_monthly_radiance.tif"
)
DEFAULT_CRIME_CSV_PATH = (
    REPO_ROOT / "data" / "geospatial" / "crime" / "kolkata_crimes_against_women_2021_2023.csv"
)
DEFAULT_CRIME_META_PATH = (
    REPO_ROOT / "data" / "geospatial" / "crime" / "kolkata_crime_metadata.json"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "data" / "processed" / "geospatial"

POI_CATEGORIES: tuple[str, ...] = (
    "police",
    "hospital",
    "clinic",
    "pharmacy",
    "restaurant",
    "shop",
    "bus_stop",
    "metro_station",
)
PRESERVED_ROAD_TAGS: tuple[str, ...] = (
    "highway",
    "name",
    "lit",
    "surface",
    "sidewalk",
    "foot",
    "oneway",
    "bridge",
    "tunnel",
)
COMPLETENESS_CHECKED_TAGS: tuple[str, ...] = ("lit", "surface", "sidewalk", "foot", "name")


def build_segment_id(osm_type: Any, osm_id: Any, part_index: int = 0) -> str:
    """Create a deterministic road-segment identifier from OSM identity and part index."""
    type_str = str(osm_type).strip() if pd.notna(osm_type) and str(osm_type).strip() else "way"
    id_str = str(osm_id).strip() if pd.notna(osm_id) else "unknown"
    return f"{type_str}:{id_str}:{part_index}"


def _is_present(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, float) and math.isnan(val):
        return False
    if pd.isna(val):
        return False
    return bool(str(val).strip())


def _extract_endpoints(geom: Any) -> list[tuple[float, float]]:
    """Return representative start/end (and part) endpoints for LineString or MultiLineString."""
    if isinstance(geom, LineString):
        coords = list(geom.coords)
        return [coords[0][:2], coords[-1][:2]] if len(coords) >= 2 else []
    if isinstance(geom, MultiLineString):
        pts: list[tuple[float, float]] = []
        for part in geom.geoms:
            coords = list(part.coords)
            if len(coords) >= 2:
                pts.append(coords[0][:2])
                pts.append(coords[-1][:2])
        return pts
    return []


def compute_network_connectivity(
    roads_metric: gpd.GeoDataFrame,
    snap_tolerance_m: float = 1.0,
    boundary_metric: gpd.GeoDataFrame | None = None,
    boundary_edge_threshold_m: float = 25.0,
) -> pd.DataFrame:
    """Compute endpoint connectivity proxies in metric CRS using snapped endpoints."""
    if snap_tolerance_m <= 0:
        raise ValueError("snap_tolerance_m must be > 0.")

    def snap(pt: tuple[float, float]) -> tuple[int, int]:
        return (int(round(pt[0] / snap_tolerance_m)), int(round(pt[1] / snap_tolerance_m)))

    node_segments: dict[tuple[int, int], set[int]] = defaultdict(set)
    seg_endpoints: list[tuple[tuple[int, int] | None, tuple[int, int] | None, set[tuple[int, int]]]] = []
    seg_raw_ends: list[tuple[tuple[float, float] | None, tuple[float, float] | None]] = []

    for idx, geom in enumerate(roads_metric.geometry):
        pts = _extract_endpoints(geom)
        if not pts:
            seg_endpoints.append((None, None, set()))
            seg_raw_ends.append((None, None))
            continue
        start_pt, end_pt = pts[0], pts[-1]
        snapped_all = {snap(p) for p in pts}
        for node in snapped_all:
            node_segments[node].add(idx)
        seg_endpoints.append((snap(start_pt), snap(end_pt), snapped_all))
        seg_raw_ends.append((start_pt, end_pt))

    boundary_line = None
    if boundary_metric is not None and not boundary_metric.empty:
        boundary_line = boundary_metric.geometry.union_all().boundary

    rows: list[dict[str, Any]] = []
    from shapely.geometry import Point

    for idx, (s_node, e_node, all_nodes) in enumerate(seg_endpoints):
        s_deg = len(node_segments[s_node]) if s_node is not None else 0
        e_deg = len(node_segments[e_node]) if e_node is not None else 0
        min_deg = min(s_deg, e_deg)
        max_deg = max(s_deg, e_deg)
        adj_segs: set[int] = set()
        for node in all_nodes:
            adj_segs.update(node_segments[node])
        adj_segs.discard(idx)
        is_dead_end = min_deg == 1

        boundary_caveat = False
        if is_dead_end and boundary_line is not None:
            raw_s, raw_e = seg_raw_ends[idx]
            for pt in (raw_s, raw_e):
                if pt is not None and Point(pt).distance(boundary_line) <= boundary_edge_threshold_m:
                    boundary_caveat = True
                    break

        rows.append(
            {
                "start_node_degree": s_deg,
                "end_node_degree": e_deg,
                "min_endpoint_degree": min_deg,
                "max_endpoint_degree": max_deg,
                "is_dead_end": is_dead_end,
                "adjacent_segment_count": len(adj_segs),
                "boundary_edge_caveat": boundary_caveat,
            }
        )

    return pd.DataFrame(rows, index=roads_metric.index)


def compute_nearby_poi_features(
    roads_metric: gpd.GeoDataFrame,
    pois_metric: gpd.GeoDataFrame,
    eta: dt.datetime,
    buffer_m: float = 200.0,
) -> pd.DataFrame:
    """Count nearby POIs by category and opening-hours status within buffer_m using spatial index."""
    if not isinstance(eta, dt.datetime) or eta.tzinfo is None or eta.utcoffset() is None:
        raise ValueError("eta must be a timezone-aware datetime.")
    if buffer_m <= 0:
        raise ValueError("buffer_m must be > 0.")

    n_roads = len(roads_metric)
    out_cols: dict[str, list[Any]] = {f"poi_count_{cat}": [0] * n_roads for cat in POI_CATEGORIES}
    out_cols["poi_count_total"] = [0] * n_roads
    out_cols["poi_open_count"] = [0] * n_roads
    out_cols["poi_closed_count"] = [0] * n_roads
    out_cols["poi_unknown_count"] = [0] * n_roads
    out_cols["poi_hours_coverage_ratio"] = [None] * n_roads

    if n_roads == 0 or pois_metric.empty:
        return pd.DataFrame(out_cols, index=roads_metric.index)

    # Deduplicate opening-hours evaluation by schedule string
    oh_col = pois_metric["opening_hours"] if "opening_hours" in pois_metric.columns else pd.Series([None] * len(pois_metric), index=pois_metric.index)
    unique_schedules = oh_col.unique().tolist()
    schedule_status_map: dict[Any, str] = {}
    for sched in unique_schedules:
        key = None if pd.isna(sched) else str(sched)
        if key not in schedule_status_map:
            schedule_status_map[key] = evaluate_opening_hours(key, eta)["status"]

    poi_statuses = oh_col.map(
        lambda s: schedule_status_map[None if pd.isna(s) else str(s)]
    ).to_numpy()
    poi_cats = pois_metric["poi_category"].to_numpy()

    roads_pos = roads_metric.reset_index(drop=True)
    pois_pos = pois_metric[["geometry"]].reset_index(drop=True)
    roads_buf = gpd.GeoDataFrame(
        {"_road_pos": np.arange(n_roads)},
        geometry=roads_pos.geometry.buffer(buffer_m),
        crs=roads_metric.crs,
    )
    pois_idx_gdf = gpd.GeoDataFrame(
        {"_poi_pos": np.arange(len(pois_pos))},
        geometry=pois_pos.geometry,
        crs=pois_metric.crs,
    )

    joined = gpd.sjoin(roads_buf, pois_idx_gdf, how="inner", predicate="intersects")
    if not joined.empty:
        pairs = joined[["_road_pos", "_poi_pos"]].drop_duplicates()
        for r_pos, p_pos in pairs.itertuples(index=False, name=None):
            cat = str(poi_cats[p_pos])
            if cat in POI_CATEGORIES:
                out_cols[f"poi_count_{cat}"][r_pos] += 1
            out_cols["poi_count_total"][r_pos] += 1

            st = poi_statuses[p_pos]
            if st == "reported_open":
                out_cols["poi_open_count"][r_pos] += 1
            elif st == "reported_closed":
                out_cols["poi_closed_count"][r_pos] += 1
            else:
                out_cols["poi_unknown_count"][r_pos] += 1

    for r_pos in range(n_roads):
        total = out_cols["poi_count_total"][r_pos]
        if total > 0:
            known = out_cols["poi_open_count"][r_pos] + out_cols["poi_closed_count"][r_pos]
            out_cols["poi_hours_coverage_ratio"][r_pos] = round(known / total, 4)

    return pd.DataFrame(out_cols, index=roads_metric.index)


def _sample_points_along_geometry(geom: Any, spacing_m: float = 100.0) -> list[tuple[float, float]]:
    """Sample points along LineString/MultiLineString at ~spacing_m intervals."""
    lines = list(geom.geoms) if isinstance(geom, MultiLineString) else [geom]
    pts: list[tuple[float, float]] = []
    for line in lines:
        if not isinstance(line, LineString) or line.is_empty:
            continue
        length = line.length
        if length == 0:
            c = list(line.coords)[0]
            pts.append((c[0], c[1]))
            continue
        n_steps = max(2, int(math.ceil(length / spacing_m)) + 1)
        for dist in np.linspace(0.0, length, n_steps):
            p = line.interpolate(float(dist))
            pts.append((p.x, p.y))
    return pts


def sample_viirs_radiance_for_roads(
    roads_metric: gpd.GeoDataFrame,
    viirs_tif_path: Path,
    month: int,
    sample_spacing_m: float = 100.0,
) -> pd.DataFrame:
    """Sample an explicit month (1-12) from the 12-band 2025 VIIRS GeoTIFF along road geometries."""
    if not isinstance(month, int) or month < 1 or month > 12:
        raise ValueError(f"viirs_month must be an integer 1..12, got: {month!r}")
    if not viirs_tif_path.is_file():
        raise FileNotFoundError(f"VIIRS GeoTIFF not found: {viirs_tif_path}")

    with rasterio.open(viirs_tif_path) as src:
        if month > src.count:
            raise ValueError(f"Requested band {month} exceeds raster band count {src.count}")
        band = src.read(month).astype(np.float64)
        nodata = src.nodata
        raster_crs = src.crs
        transform = src.transform
        height, width = band.shape

    roads_raster = (
        roads_metric
        if str(roads_metric.crs) == str(raster_crs)
        else roads_metric.to_crs(raster_crs)
    )

    records: list[dict[str, Any]] = []
    year_month = f"2025-{month:02d}"
    for geom in roads_raster.geometry:
        pts = _sample_points_along_geometry(geom, spacing_m=sample_spacing_m)
        unique_pixels: set[tuple[int, int]] = set()
        for x, y in pts:
            r, c = rasterio.transform.rowcol(transform, x, y)
            if 0 <= r < height and 0 <= c < width:
                unique_pixels.add((r, c))

        valid_vals: list[float] = []
        for r, c in unique_pixels:
            val = float(band[r, c])
            if not math.isfinite(val):
                continue
            if nodata is not None and not math.isnan(float(nodata)) and math.isclose(val, float(nodata)):
                continue
            valid_vals.append(val)

        if valid_vals:
            records.append(
                {
                    "viirs_month": year_month,
                    "viirs_radiance_mean": float(np.mean(valid_vals)),
                    "viirs_radiance_min": float(np.min(valid_vals)),
                    "viirs_radiance_max": float(np.max(valid_vals)),
                    "viirs_valid_pixel_count": len(valid_vals),
                    "viirs_has_valid_data": True,
                }
            )
        else:
            records.append(
                {
                    "viirs_month": year_month,
                    "viirs_radiance_mean": None,
                    "viirs_radiance_min": None,
                    "viirs_radiance_max": None,
                    "viirs_valid_pixel_count": 0,
                    "viirs_has_valid_data": False,
                }
            )

    return pd.DataFrame(records, index=roads_metric.index)


def load_city_crime_context(
    crime_annual_csv: Path = DEFAULT_CRIME_CSV_PATH,
    crime_metadata_json: Path = DEFAULT_CRIME_META_PATH,
) -> dict[str, Any]:
    """Load and validate city-level NCRB crime context without attaching it to individual roads."""
    if not crime_annual_csv.is_file():
        raise FileNotFoundError(f"NCRB annual CSV not found: {crime_annual_csv}")
    if not crime_metadata_json.is_file():
        raise FileNotFoundError(f"NCRB metadata JSON not found: {crime_metadata_json}")

    annual_df = pd.read_csv(crime_annual_csv)
    meta = json.loads(crime_metadata_json.read_text(encoding="utf-8"))

    annual_records = []
    for _, row in annual_df.iterrows():
        annual_records.append(
            {
                "year": int(row["year"]),
                "registered_cases_i": int(row["registered_cases_i"]),
                "crime_rate_per_lakh_r": None
                if pd.isna(row["crime_rate_per_lakh_r"])
                else float(row["crime_rate_per_lakh_r"]),
            }
        )

    return {
        "spatial_granularity": "metropolitan_city",
        "reporting_geography": meta.get("reporting_geography", "Kolkata Metropolitan City"),
        "report_name": meta.get("report_name", "Crime in India 2023"),
        "official_source": meta.get("official_source"),
        "annual_totals": annual_records,
        "limitations": meta.get("limitations", []),
        "note": (
            "City-level registered police cases only; not attached to individual road segments."
        ),
    }


def build_road_safety_features(
    roads_path: Path = DEFAULT_ROADS_PATH,
    pois_path: Path = DEFAULT_POIS_PATH,
    eta: dt.datetime | None = None,
    viirs_tif_path: Path = DEFAULT_VIIRS_PATH,
    viirs_month: int | None = None,
    boundary_path: Path | None = DEFAULT_BOUNDARY_PATH,
    poi_buffer_m: float = 200.0,
) -> gpd.GeoDataFrame:
    """Build road-segment-level spatial features for Kolkata District."""
    if eta is None or not isinstance(eta, dt.datetime) or eta.tzinfo is None or eta.utcoffset() is None:
        raise ValueError("eta must be a timezone-aware datetime.")
    if viirs_month is None:
        raise ValueError("viirs_month (1-12) must be explicitly supplied.")
    if not roads_path.is_file():
        raise FileNotFoundError(f"Roads GeoJSON not found: {roads_path}")
    if not pois_path.is_file():
        raise FileNotFoundError(f"POIs GeoJSON not found: {pois_path}")

    roads = gpd.read_file(roads_path)
    pois = gpd.read_file(pois_path)
    if roads.empty:
        raise ValueError(f"Roads file is empty: {roads_path}")

    roads_metric = roads.to_crs(METRIC_CRS)
    pois_metric = pois.to_crs(METRIC_CRS) if not pois.empty else pois

    boundary_metric = None
    if boundary_path is not None and boundary_path.is_file():
        boundary_metric = gpd.read_file(boundary_path).to_crs(METRIC_CRS)

    # Deterministic segment IDs (track part index if osm_id repeats)
    seen_ids: dict[str, int] = defaultdict(int)
    segment_ids: list[str] = []
    for _, row in roads_metric.iterrows():
        base_key = f"{row.get('osm_type', 'way')}:{row.get('id', 'unknown')}"
        part_idx = seen_ids[base_key]
        seen_ids[base_key] += 1
        segment_ids.append(build_segment_id(row.get("osm_type"), row.get("id"), part_idx))

    base_df = pd.DataFrame(index=roads_metric.index)
    base_df["segment_id"] = segment_ids
    base_df["osm_id"] = roads_metric["id"] if "id" in roads_metric.columns else None
    base_df["osm_type"] = roads_metric["osm_type"] if "osm_type" in roads_metric.columns else None
    base_df["length_m"] = roads_metric.geometry.length.round(3)

    for tag in PRESERVED_ROAD_TAGS:
        base_df[tag] = roads_metric[tag] if tag in roads_metric.columns else None

    # Coverage / uncertainty flags
    base_df["has_lit_tag"] = base_df["lit"].map(_is_present)
    base_df["has_surface_tag"] = base_df["surface"].map(_is_present)
    base_df["has_sidewalk_tag"] = base_df["sidewalk"].map(_is_present)
    base_df["missing_osm_tag_count"] = [
        sum(0 if _is_present(row[t]) else 1 for t in COMPLETENESS_CHECKED_TAGS)
        for _, row in base_df.iterrows()
    ]

    poi_df = compute_nearby_poi_features(roads_metric, pois_metric, eta=eta, buffer_m=poi_buffer_m)
    conn_df = compute_network_connectivity(roads_metric, snap_tolerance_m=1.0, boundary_metric=boundary_metric)
    viirs_df = sample_viirs_radiance_for_roads(roads_metric, viirs_tif_path=viirs_tif_path, month=viirs_month)

    combined = pd.concat([base_df, poi_df, conn_df, viirs_df], axis=1)
    out_gdf = gpd.GeoDataFrame(combined, geometry=roads.to_crs(OUTPUT_CRS).geometry, crs=OUTPUT_CRS)
    return out_gdf


def export_road_features(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    eta: dt.datetime | None = None,
    viirs_month: int | None = None,
    roads_path: Path = DEFAULT_ROADS_PATH,
    pois_path: Path = DEFAULT_POIS_PATH,
    viirs_tif_path: Path = DEFAULT_VIIRS_PATH,
    crime_annual_path: Path = DEFAULT_CRIME_CSV_PATH,
    crime_metadata_path: Path = DEFAULT_CRIME_META_PATH,
    boundary_path: Path | None = DEFAULT_BOUNDARY_PATH,
    poi_buffer_m: float = 200.0,
) -> dict[str, Any]:
    """Generate and write GeoJSON features and companion metadata JSON."""
    t0 = time.perf_counter()
    if eta is None:
        raise ValueError("eta must be provided as a timezone-aware datetime.")
    if viirs_month is None:
        raise ValueError("viirs_month (1-12) must be explicitly provided.")

    features_gdf = build_road_safety_features(
        roads_path=roads_path,
        pois_path=pois_path,
        eta=eta,
        viirs_tif_path=viirs_tif_path,
        viirs_month=viirs_month,
        boundary_path=boundary_path,
        poi_buffer_m=poi_buffer_m,
    )
    crime_context = load_city_crime_context(crime_annual_path, crime_metadata_path)

    output_dir.mkdir(parents=True, exist_ok=True)
    geojson_path = output_dir / "road_segment_features.geojson"
    metadata_path = output_dir / "road_segment_features.metadata.json"

    features_gdf.to_file(geojson_path, driver="GeoJSON")

    local_eta = eta.astimezone(KOLKATA_TZ)
    runtime_sec = round(time.perf_counter() - t0, 3)
    metadata = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "runtime_seconds": runtime_sec,
        "eta_asia_kolkata": local_eta.isoformat(),
        "crs_output": OUTPUT_CRS,
        "crs_metric": METRIC_CRS,
        "poi_buffer_meters": poi_buffer_m,
        "viirs_year": 2025,
        "viirs_month": viirs_month,
        "viirs_pixel_size_meters": 450.0,
        "feature_count": int(len(features_gdf)),
        "sources": {
            "roads": str(roads_path),
            "pois": str(pois_path),
            "viirs": str(viirs_tif_path),
            "crime_csv": str(crime_annual_path),
            "crime_metadata": str(crime_metadata_path),
        },
        "city_crime_context": crime_context,
        "limitations": [
            "No safety scores are computed; this output provides spatial evidence features only.",
            "OSM tags and opening_hours are volunteered community metadata, not live confirmation.",
            "VIIRS radiance is 450 m coarse ambient brightness from 2025 and is not streetlight truth.",
            "Missing VIIRS pixels (e.g. July 2025 monsoon cloud cover) are preserved as null/NaN.",
            "NCRB crime statistics are city-level aggregates for Kolkata Metropolitan City and are not disaggregated to road segments.",
        ],
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return {
        "geojson_path": geojson_path,
        "metadata_path": metadata_path,
        "feature_count": len(features_gdf),
        "runtime_seconds": runtime_sec,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build PathPilot road-segment spatial features.")
    parser.add_argument(
        "--eta",
        required=True,
        help="Timezone-aware ISO 8601 ETA (e.g. 2025-12-06T20:00:00+05:30).",
    )
    parser.add_argument(
        "--viirs-month",
        type=int,
        required=True,
        help="Explicit 2025 VIIRS band month (1-12).",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args(argv)

    eta_dt = dt.datetime.fromisoformat(args.eta)
    res = export_road_features(
        output_dir=args.output_dir,
        eta=eta_dt,
        viirs_month=args.viirs_month,
    )
    print(f"Wrote features : {res['geojson_path']} ({res['feature_count']} segments)")
    print(f"Wrote metadata : {res['metadata_path']} ({res['runtime_seconds']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
