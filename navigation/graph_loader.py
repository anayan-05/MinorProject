"""OSMnx/NetworkX road graph loader, noding, POI spatial attachment, and snapping."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import networkx as nx
import numpy as np
from pyproj import Geod, Transformer
from scipy.spatial import cKDTree

from navigation.config import (
    ALLOWED_FOOT_OVERRIDES,
    DEFAULT_POIS_GEOJSON,
    DEFAULT_POIS_METADATA,
    DEFAULT_ROADS_GEOJSON,
    DEFAULT_ROADS_METADATA,
    DEFAULT_WALKING_SPEED_MPS,
    KOLKATA_METRIC_CRS,
    RESTRICTED_ACCESS_VALUES,
    WALKING_SPEED_MPS_BY_HIGHWAY,
    WGS84_CRS,
)

_GEOD = Geod(ellps="WGS84")
_TO_METRIC = Transformer.from_crs(WGS84_CRS, KOLKATA_METRIC_CRS, always_xy=True)


@dataclass(frozen=True)
class PoiRecord:
    """Lightweight immutable representation of a verified OSM POI feature."""

    poi_id: str
    osm_id: Optional[int]
    osm_type: Optional[str]
    poi_category: str
    name: Optional[str]
    lon: float
    lat: float
    opening_hours: Optional[str]
    phone: Optional[str]
    operator: Optional[str]
    addr_street: Optional[str]
    addr_postcode: Optional[str]
    website: Optional[str]
    timestamp: Optional[int]
    tags: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SnapResult:
    """Result of snapping a WGS84 [lon, lat] coordinate to the road graph."""

    node_id: Any
    snapped_lon: float
    snapped_lat: float
    snap_distance_m: float
    within_threshold: bool
    warning: Optional[str] = None


@dataclass
class RoadNetworkBundle:
    """Loaded NetworkX/OSMnx-compatible graph paired with spatial index & provenance."""

    graph: nx.MultiDiGraph
    pois: List[PoiRecord]
    node_ids: List[Any]
    node_kdtree_metric: Optional[cKDTree]
    node_metric_coords: np.ndarray
    roads_metadata: Dict[str, Any]
    pois_metadata: Dict[str, Any]
    edge_pois: Dict[Tuple[Any, Any, int], List[PoiRecord]] = field(default_factory=dict)
    bounds_wgs84: Optional[Tuple[float, float, float, float]] = None

    def snap_coordinate(
        self,
        lon: float,
        lat: float,
        max_snap_distance_m: float = 750.0,
        label: str = "point",
    ) -> SnapResult:
        """Snap [lon, lat] (EPSG:4326) to the nearest graph node in EPSG:32645."""
        if self.node_kdtree_metric is None or len(self.node_ids) == 0:
            raise ValueError("Road network graph is empty; cannot snap coordinates.")
        if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
            raise ValueError(f"Invalid WGS84 coordinate for {label}: [{lon}, {lat}]")

        mx, my = _TO_METRIC.transform(lon, lat)
        dist_m, idx = self.node_kdtree_metric.query([mx, my], k=1)
        dist_m = float(dist_m)
        node_id = self.node_ids[int(idx)]
        node_data = self.graph.nodes[node_id]
        snapped_lon = float(node_data["x"])
        snapped_lat = float(node_data["y"])
        within = dist_m <= max_snap_distance_m
        warning = None
        if not within:
            warning = (
                f"{label} [{lon:.5f}, {lat:.5f}] is {dist_m:.1f} m from nearest mapped "
                f"road node (exceeds {max_snap_distance_m:.0f} m threshold)."
            )
        return SnapResult(
            node_id=node_id,
            snapped_lon=snapped_lon,
            snapped_lat=snapped_lat,
            snap_distance_m=round(dist_m, 2),
            within_threshold=within,
            warning=warning,
        )


def _round_coord(coord: Sequence[float], decimals: int = 7) -> Tuple[float, float]:
    return (round(float(coord[0]), decimals), round(float(coord[1]), decimals))


def _linestring_length_m(coords: Sequence[Sequence[float]]) -> float:
    if len(coords) < 2:
        return 0.0
    lons = [float(c[0]) for c in coords]
    lats = [float(c[1]) for c in coords]
    return float(_GEOD.line_length(lons, lats))


def _walking_speed_for_highway(highway: Optional[str]) -> float:
    if not highway:
        return DEFAULT_WALKING_SPEED_MPS
    if isinstance(highway, list):
        highway = highway[0] if highway else ""
    return WALKING_SPEED_MPS_BY_HIGHWAY.get(str(highway), DEFAULT_WALKING_SPEED_MPS)


def _is_restricted_for_pedestrians(props: Dict[str, Any]) -> bool:
    access = str(props.get("access") or "").strip().lower()
    foot = str(props.get("foot") or "").strip().lower()
    if foot in ALLOWED_FOOT_OVERRIDES:
        return False
    if foot == "no":
        return True
    return access in RESTRICTED_ACCESS_VALUES


def _extract_poi_point(geometry: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if not coords:
        return None
    if gtype == "Point":
        return (float(coords[0]), float(coords[1]))
    if gtype == "Polygon" and coords and coords[0]:
        ring = coords[0]
        lon = sum(float(p[0]) for p in ring) / len(ring)
        lat = sum(float(p[1]) for p in ring) / len(ring)
        return (lon, lat)
    if gtype == "MultiPolygon" and coords and coords[0] and coords[0][0]:
        ring = coords[0][0]
        lon = sum(float(p[0]) for p in ring) / len(ring)
        lat = sum(float(p[1]) for p in ring) / len(ring)
        return (lon, lat)
    return None


def load_pois_from_geojson(pois_path: Path = DEFAULT_POIS_GEOJSON) -> List[PoiRecord]:
    """Load Amisa's clipped OSM POIs GeoJSON into PoiRecord objects."""
    if not pois_path.is_file():
        raise FileNotFoundError(f"POIs GeoJSON not found: {pois_path}")
    raw = json.loads(pois_path.read_text(encoding="utf-8"))
    records: List[PoiRecord] = []
    for idx, feat in enumerate(raw.get("features", [])):
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        pt = _extract_poi_point(geom)
        if pt is None:
            continue
        tags = props.get("tags") if isinstance(props.get("tags"), dict) else {}
        phone = props.get("phone") or tags.get("contact:phone") or tags.get("phone")
        osm_id = props.get("id")
        osm_type = props.get("osm_type")
        poi_id = f"{osm_type or 'poi'}:{osm_id if osm_id is not None else idx}"
        records.append(
            PoiRecord(
                poi_id=poi_id,
                osm_id=int(osm_id) if osm_id is not None else None,
                osm_type=str(osm_type) if osm_type is not None else None,
                poi_category=str(props.get("poi_category") or "unknown"),
                name=props.get("name"),
                lon=pt[0],
                lat=pt[1],
                opening_hours=props.get("opening_hours"),
                phone=str(phone) if phone else None,
                operator=props.get("operator"),
                addr_street=props.get("addr:street"),
                addr_postcode=props.get("addr:postcode"),
                website=props.get("website"),
                timestamp=int(props["timestamp"]) if props.get("timestamp") is not None else None,
                tags=tags,
            )
        )
    return records


def build_graph_from_road_features(
    features: Iterable[Dict[str, Any]],
    pois: Optional[Sequence[PoiRecord]] = None,
    exclude_restricted_access: bool = True,
    poi_attachment_radius_m: float = 100.0,
    roads_metadata: Optional[Dict[str, Any]] = None,
    pois_metadata: Optional[Dict[str, Any]] = None,
) -> RoadNetworkBundle:
    """Build a properly noded OSMnx-compatible MultiDiGraph from road GeoJSON features.

    OSM road ways in pyrosm exports frequently cross or meet at intermediate vertices.
    We count vertex occurrences across all lines and split each LineString at any
    shared intermediate vertex so graph topology reflects real street intersections.
    """
    feat_list = list(features)
    vertex_counts: Counter[Tuple[float, float]] = Counter()
    line_records: List[Tuple[Dict[str, Any], List[Tuple[float, float]]]] = []

    for feat in feat_list:
        props = feat.get("properties") or {}
        if exclude_restricted_access and _is_restricted_for_pedestrians(props):
            continue
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates") or []
        raw_lines: List[Any] = []
        if gtype == "LineString":
            raw_lines = [coords]
        elif gtype == "MultiLineString":
            raw_lines = list(coords)
        for line in raw_lines:
            pts = [_round_coord(pt) for pt in line]
            if len(pts) < 2:
                continue
            line_records.append((props, pts))
            for pt in set(pts):
                vertex_counts[pt] += 1

    graph = nx.MultiDiGraph(crs=WGS84_CRS, name="pathpilot_kolkata_pedestrian")
    coord_to_node: Dict[Tuple[float, float], int] = {}
    next_node_id = 1
    segment_seq = 0

    def _get_or_add_node(pt: Tuple[float, float]) -> int:
        nonlocal next_node_id
        nid = coord_to_node.get(pt)
        if nid is None:
            nid = next_node_id
            next_node_id += 1
            coord_to_node[pt] = nid
            graph.add_node(nid, osmid=nid, x=pt[0], y=pt[1])
        return nid

    for props, pts in line_records:
        seg_start = 0
        highway = props.get("highway")
        speed_mps = _walking_speed_for_highway(highway)
        lit = props.get("lit")
        surface = props.get("surface")
        sidewalk = props.get("sidewalk")
        name = props.get("name")
        osm_id = props.get("id")
        osm_ts = props.get("timestamp")
        restricted = _is_restricted_for_pedestrians(props)

        for i in range(1, len(pts)):
            if i == len(pts) - 1 or vertex_counts[pts[i]] > 1:
                sub_pts = pts[seg_start : i + 1]
                seg_start = i
                if len(sub_pts) < 2 or sub_pts[0] == sub_pts[-1]:
                    continue
                length_m = _linestring_length_m(sub_pts)
                if length_m <= 0.0:
                    continue
                u = _get_or_add_node(sub_pts[0])
                v = _get_or_add_node(sub_pts[-1])
                travel_time_s = length_m / speed_mps
                segment_seq += 1
                way_key = f"{osm_id if osm_id is not None else 'seg'}:{segment_seq}"

                common_attrs = {
                    "osm_id": osm_id,
                    "way_key": way_key,
                    "highway": highway,
                    "name": name,
                    "lit": lit,
                    "surface": surface,
                    "sidewalk": sidewalk,
                    "oneway": props.get("oneway"),
                    "restricted_access": restricted,
                    "timestamp": osm_ts,
                    "length": round(length_m, 3),
                    "walking_speed_mps": speed_mps,
                    "travel_time_s": round(travel_time_s, 3),
                }
                # Pedestrian networks are traversable in both directions
                graph.add_edge(u, v, geometry_coords=list(sub_pts), **common_attrs)
                graph.add_edge(v, u, geometry_coords=list(reversed(sub_pts)), **common_attrs)

    node_ids = list(graph.nodes())
    if node_ids:
        lons = np.array([graph.nodes[n]["x"] for n in node_ids], dtype=float)
        lats = np.array([graph.nodes[n]["y"] for n in node_ids], dtype=float)
        mx, my = _TO_METRIC.transform(lons, lats)
        node_metric_coords = np.column_stack([mx, my])
        node_kdtree: Optional[cKDTree] = cKDTree(node_metric_coords)
        bounds = (
            float(lons.min()),
            float(lats.min()),
            float(lons.max()),
            float(lats.max()),
        )
    else:
        node_metric_coords = np.empty((0, 2), dtype=float)
        node_kdtree = None
        bounds = None

    poi_list = list(pois) if pois is not None else []
    edge_pois = _attach_pois_to_edges(
        graph=graph,
        pois=poi_list,
        radius_m=poi_attachment_radius_m,
    )

    return RoadNetworkBundle(
        graph=graph,
        pois=poi_list,
        node_ids=node_ids,
        node_kdtree_metric=node_kdtree,
        node_metric_coords=node_metric_coords,
        roads_metadata=roads_metadata or {},
        pois_metadata=pois_metadata or {},
        edge_pois=edge_pois,
        bounds_wgs84=bounds,
    )


def _attach_pois_to_edges(
    graph: nx.MultiDiGraph,
    pois: Sequence[PoiRecord],
    radius_m: float,
) -> Dict[Tuple[Any, Any, int], List[PoiRecord]]:
    """Attach POIs within `radius_m` (in EPSG:32645) of sampled points along each edge."""
    edge_pois: Dict[Tuple[Any, Any, int], List[PoiRecord]] = {}
    if not pois or graph.number_of_edges() == 0:
        return edge_pois

    poi_lons = np.array([p.lon for p in pois], dtype=float)
    poi_lats = np.array([p.lat for p in pois], dtype=float)
    px, py = _TO_METRIC.transform(poi_lons, poi_lats)
    poi_tree = cKDTree(np.column_stack([px, py]))

    edges_list = list(graph.edges(keys=True, data=True))
    sample_lons: List[float] = []
    sample_lats: List[float] = []
    sample_edge_idx: List[int] = []

    step_m = max(40.0, radius_m * 0.8)
    for idx, (u, v, _, data) in enumerate(edges_list):
        coords = data.get("geometry_coords")
        if not coords or len(coords) < 2:
            coords = [
                (float(graph.nodes[u]["x"]), float(graph.nodes[u]["y"])),
                (float(graph.nodes[v]["x"]), float(graph.nodes[v]["y"])),
            ]
        length_m = float(data.get("length", 0.0))
        n_samples = max(3, int(length_m // step_m) + 2)
        # Interpolate evenly across coordinate vertices + midpoint
        for si in range(n_samples):
            frac = si / (n_samples - 1)
            pos = frac * (len(coords) - 1)
            lo = int(pos)
            hi = min(lo + 1, len(coords) - 1)
            t = pos - lo
            lon = float(coords[lo][0]) * (1.0 - t) + float(coords[hi][0]) * t
            lat = float(coords[lo][1]) * (1.0 - t) + float(coords[hi][1]) * t
            sample_lons.append(lon)
            sample_lats.append(lat)
            sample_edge_idx.append(idx)

    ex, ey = _TO_METRIC.transform(
        np.array(sample_lons, dtype=float),
        np.array(sample_lats, dtype=float),
    )
    matches = poi_tree.query_ball_point(np.column_stack([ex, ey]), r=radius_m)

    edge_poi_sets: Dict[int, set[int]] = {}
    for s_idx, poi_indices in enumerate(matches):
        if not poi_indices:
            continue
        e_idx = sample_edge_idx[s_idx]
        bucket = edge_poi_sets.setdefault(e_idx, set())
        bucket.update(int(pi) for pi in poi_indices)

    for e_idx, poi_set in edge_poi_sets.items():
        u, v, k, _ = edges_list[e_idx]
        edge_pois[(u, v, k)] = [pois[pi] for pi in sorted(poi_set)]

    return edge_pois


def load_kolkata_network(
    roads_path: Path = DEFAULT_ROADS_GEOJSON,
    pois_path: Path = DEFAULT_POIS_GEOJSON,
    roads_metadata_path: Path = DEFAULT_ROADS_METADATA,
    pois_metadata_path: Path = DEFAULT_POIS_METADATA,
    exclude_restricted_access: bool = True,
    poi_attachment_radius_m: float = 100.0,
) -> RoadNetworkBundle:
    """Load Amisa's Kolkata District pedestrian road network and POIs into a RoadNetworkBundle."""
    if not roads_path.is_file():
        raise FileNotFoundError(f"Roads GeoJSON not found: {roads_path}")

    roads_raw = json.loads(roads_path.read_text(encoding="utf-8"))
    roads_meta = (
        json.loads(roads_metadata_path.read_text(encoding="utf-8"))
        if roads_metadata_path.is_file()
        else {}
    )
    pois_meta = (
        json.loads(pois_metadata_path.read_text(encoding="utf-8"))
        if pois_metadata_path.is_file()
        else {}
    )
    pois = load_pois_from_geojson(pois_path) if pois_path.is_file() else []

    return build_graph_from_road_features(
        features=roads_raw.get("features", []),
        pois=pois,
        exclude_restricted_access=exclude_restricted_access,
        poi_attachment_radius_m=poi_attachment_radius_m,
        roads_metadata=roads_meta,
        pois_metadata=pois_meta,
    )


def load_graph_from_osmnx_graphml(
    graphml_path: Path,
    pois: Optional[Sequence[PoiRecord]] = None,
    poi_attachment_radius_m: float = 100.0,
) -> RoadNetworkBundle:
    """Load a graph exported by OSMnx GraphML into a RoadNetworkBundle."""
    import osmnx as ox

    G = ox.load_graphml(filepath=graphml_path)
    if not isinstance(G, nx.MultiDiGraph):
        G = nx.MultiDiGraph(G)
    G.graph.setdefault("crs", WGS84_CRS)
    for u, v, k, data in G.edges(keys=True, data=True):
        length_m = float(data.get("length", 0.0))
        if length_m <= 0.0:
            ux, uy = float(G.nodes[u]["x"]), float(G.nodes[u]["y"])
            vx, vy = float(G.nodes[v]["x"]), float(G.nodes[v]["y"])
            length_m = _linestring_length_m([(ux, uy), (vx, vy)])
            data["length"] = round(length_m, 3)
        speed = _walking_speed_for_highway(data.get("highway"))
        data.setdefault("walking_speed_mps", speed)
        data.setdefault("travel_time_s", round(length_m / speed, 3))
        data.setdefault("way_key", f"{u}-{v}-{k}")

    node_ids = list(G.nodes())
    lons = np.array([float(G.nodes[n]["x"]) for n in node_ids], dtype=float)
    lats = np.array([float(G.nodes[n]["y"]) for n in node_ids], dtype=float)
    mx, my = _TO_METRIC.transform(lons, lats)
    coords = np.column_stack([mx, my])
    kdtree = cKDTree(coords) if len(node_ids) else None
    bounds = (
        (float(lons.min()), float(lats.min()), float(lons.max()), float(lats.max()))
        if len(node_ids)
        else None
    )
    poi_list = list(pois) if pois else []
    edge_pois = _attach_pois_to_edges(G, poi_list, radius_m=poi_attachment_radius_m)

    return RoadNetworkBundle(
        graph=G,
        pois=poi_list,
        node_ids=node_ids,
        node_kdtree_metric=kdtree,
        node_metric_coords=coords,
        roads_metadata={"source": "osmnx_graphml", "path": str(graphml_path)},
        pois_metadata={},
        edge_pois=edge_pois,
        bounds_wgs84=bounds,
    )
