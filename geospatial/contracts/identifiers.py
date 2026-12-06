"""Deterministic location, segment, and corridor identifiers for PathPilot."""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROADS_PATH = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pedestrian_roads.geojson"
)
DEFAULT_REGISTRY_PATH = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_location_id_registry.csv"
)

LOCATION_ID_RE = re.compile(r"^kolkata_seg_[a-z]+_[0-9]+_[0-9]+$")
CORRIDOR_ID_RE = re.compile(r"^kolkata_cor_[a-z0-9_]+$")
SEGMENT_ID_RE = re.compile(r"^[a-z]+:[0-9]+:[0-9]+$")


def parse_segment_id(segment_id: str) -> tuple[str, int, int]:
    """Parse '{osm_type}:{osm_id}:{part_index}' into (osm_type, osm_id, part_index)."""
    if not isinstance(segment_id, str) or not SEGMENT_ID_RE.match(segment_id):
        raise ValueError(f"Invalid segment_id format: {segment_id!r}")
    osm_type, osm_id_str, part_str = segment_id.split(":")
    return osm_type, int(osm_id_str), int(part_str)


def make_location_id(segment_id: str) -> str:
    """Create a deterministic, URL-safe location_id from segment_id."""
    osm_type, osm_id, part_idx = parse_segment_id(segment_id)
    return f"kolkata_seg_{osm_type}_{osm_id}_{part_idx}"


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")
    return slug or "unnamed"


def make_corridor_id(name: Any, osm_type: str, osm_id: int | str) -> str:
    """Create a deterministic corridor_id from street name or OSM identity fallback."""
    if name is not None and str(name).strip() and str(name).strip().lower() not in ("nan", "none"):
        return f"kolkata_cor_{_slugify(str(name))}"
    return f"kolkata_cor_unnamed_{osm_type.strip().lower()}_{int(osm_id)}"


def export_location_id_registry(
    roads_path: Path = DEFAULT_ROADS_PATH,
    output_csv_path: Path = DEFAULT_REGISTRY_PATH,
) -> Path:
    """Export deterministic segment_id -> location_id, corridor_id CSV registry."""
    if not roads_path.is_file():
        raise FileNotFoundError(f"Roads GeoJSON not found: {roads_path}")

    roads = gpd.read_file(roads_path, ignore_geometry=True)
    seen: dict[str, int] = defaultdict(int)
    rows: list[dict[str, Any]] = []
    for _, row in roads.iterrows():
        osm_type = str(row.get("osm_type", "way") or "way").strip()
        osm_id = int(row["id"])
        base_key = f"{osm_type}:{osm_id}"
        part_idx = seen[base_key]
        seen[base_key] += 1

        seg_id = f"{osm_type}:{osm_id}:{part_idx}"
        rows.append(
            {
                "segment_id": seg_id,
                "location_id": make_location_id(seg_id),
                "corridor_id": make_corridor_id(row.get("name"), osm_type, osm_id),
                "osm_type": osm_type,
                "osm_id": osm_id,
            }
        )

    df = pd.DataFrame(rows)
    if df["segment_id"].duplicated().any():
        raise ValueError("Duplicate segment_id detected during registry export.")
    if df["location_id"].duplicated().any():
        raise ValueError("Duplicate location_id detected during registry export.")

    output_csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_csv_path, index=False)
    return output_csv_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export Kolkata location_id registry CSV.")
    parser.add_argument("--roads", type=Path, default=DEFAULT_ROADS_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_REGISTRY_PATH)
    args = parser.parse_args(argv)

    out = export_location_id_registry(roads_path=args.roads, output_csv_path=args.output)
    print(f"Wrote registry: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
