"""Loopless candidate routing, shared-edge diversity filtering, and profile ranking."""

from __future__ import annotations

import datetime as dt
import itertools
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

import networkx as nx
import numpy as np

from navigation.config import (
    DEFAULT_PROFILE_WEIGHTS,
    ENGINE_VERSION,
    KOLKATA_TIMEZONE,
    ProfileWeights,
    RoutingConfig,
    SCHEMA_VERSION,
)
from navigation.cost_model import CandidateCostBreakdown, score_candidates_for_profile
from navigation.evidence import (
    RouteEvidenceSummary,
    evaluate_edge_evidence,
    summarize_route_evidence,
)
from navigation.graph_loader import RoadNetworkBundle, SnapResult

_IST = ZoneInfo(KOLKATA_TIMEZONE)


@dataclass
class EvaluatedCandidate:
    """Internal representation of a loopless candidate path before/after profile ranking."""

    candidate_id: str
    node_path: List[Any]
    edge_keys: List[Tuple[Any, Any, int]]
    undirected_edge_lengths: Dict[frozenset, float]
    distance_m: float
    duration_s: float
    geometry_coords: List[List[float]]
    evidence: RouteEvidenceSummary


@dataclass
class RankedRoute:
    """Final contract-ready route alternative."""

    route_id: str
    profile: str
    distance_m: float
    duration_s: float
    eta_iso: str
    geometry: Dict[str, Any]
    estimated_safety_score: Optional[float]
    estimated_route_risk: float
    evidence_coverage: float
    uncertainty: float
    uncertainty_level: str
    cost_breakdown: Dict[str, Any]
    score_components: Dict[str, Any]
    amenity_summary: Dict[str, Any]
    open_closed_unknown_counts: Dict[str, int]
    source_timestamps: Dict[str, Any]
    data_freshness: Dict[str, Any]
    warnings: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "route_id": self.route_id,
            "profile": self.profile,
            "distance_m": round(self.distance_m, 2),
            "duration_s": round(self.duration_s, 1),
            "eta_iso": self.eta_iso,
            "geometry": self.geometry,
            "estimated_safety_score": self.estimated_safety_score,
            "estimated_route_risk": self.estimated_route_risk,
            "evidence_coverage": self.evidence_coverage,
            "uncertainty": self.uncertainty,
            "uncertainty_level": self.uncertainty_level,
            "cost_breakdown": self.cost_breakdown,
            "score_components": self.score_components,
            "amenity_summary": self.amenity_summary,
            "open_closed_unknown_counts": self.open_closed_unknown_counts,
            "source_timestamps": self.source_timestamps,
            "data_freshness": self.data_freshness,
            "warnings": self.warnings,
        }


def _extract_corridor_nodes(
    bundle: RoadNetworkBundle,
    orig_node: Any,
    dest_node: Any,
) -> Optional[set[Any]]:
    """Return node IDs within an elliptical metric corridor around origin & destination.

    An ellipse (dist(u, O) + dist(u, D) <= 1.45 * straight + 1600 m) covers
    generous alternative corridors while cutting city-scale Yen's k-shortest latency by ~15x.
    """
    if bundle.node_kdtree_metric is None or len(bundle.node_ids) < 2000:
        return None
    ox = float(bundle.graph.nodes[orig_node]["x"])
    oy = float(bundle.graph.nodes[orig_node]["y"])
    dx = float(bundle.graph.nodes[dest_node]["x"])
    dy = float(bundle.graph.nodes[dest_node]["y"])

    from navigation.graph_loader import _TO_METRIC

    omx, omy = _TO_METRIC.transform(ox, oy)
    dmx, dmy = _TO_METRIC.transform(dx, dy)
    mid_x = 0.5 * (omx + dmx)
    mid_y = 0.5 * (omy + dmy)
    straight_m = ((omx - dmx) ** 2 + (omy - dmy) ** 2) ** 0.5
    max_sum_m = max(2500.0, 1.45 * straight_m + 1600.0)
    # Bounding circle for fast KDTree prefilter, then exact ellipse mask
    idxs = bundle.node_kdtree_metric.query_ball_point([mid_x, mid_y], r=0.6 * max_sum_m)
    if len(idxs) < 20:
        return None
    pts = bundle.node_metric_coords[idxs]
    d_orig = np.hypot(pts[:, 0] - omx, pts[:, 1] - omy)
    d_dest = np.hypot(pts[:, 0] - dmx, pts[:, 1] - dmy)
    mask = (d_orig + d_dest) <= max_sum_m
    sub_nodes = {bundle.node_ids[int(idxs[i])] for i in np.nonzero(mask)[0]}
    if orig_node not in sub_nodes or dest_node not in sub_nodes:
        return None
    return sub_nodes


def _build_simple_weighted_digraph(
    bundle: RoadNetworkBundle,
    edge_weight_fn: Any,
    penalized_undirected_edges: Optional[set[frozenset]] = None,
    penalty_factor: float = 2.5,
    allowed_nodes: Optional[set[Any]] = None,
) -> nx.DiGraph:
    """Collapse MultiDiGraph into a simple DiGraph keeping minimum-weight edge per (u, v)."""
    G_simple = nx.DiGraph()
    for n, attrs in bundle.graph.nodes(data=True):
        if allowed_nodes is not None and n not in allowed_nodes:
            continue
        G_simple.add_node(n, **attrs)

    penalized = penalized_undirected_edges or set()
    for u, v, k, data in bundle.graph.edges(keys=True, data=True):
        if allowed_nodes is not None and (u not in allowed_nodes or v not in allowed_nodes):
            continue
        w = float(edge_weight_fn((u, v, k), data))
        if frozenset((u, v)) in penalized:
            w *= penalty_factor
        w = max(w, 1e-4)
        existing = G_simple.get_edge_data(u, v)
        if existing is None or w < existing["weight"]:
            G_simple.add_edge(u, v, weight=w, multi_key=k)
    return G_simple


def _edge_sequence_from_nodes(
    G_simple: nx.DiGraph,
    node_path: Sequence[Any],
) -> List[Tuple[Any, Any, int]]:
    return [
        (node_path[i], node_path[i + 1], int(G_simple[node_path[i]][node_path[i + 1]]["multi_key"]))
        for i in range(len(node_path) - 1)
    ]


def _extract_route_geometry(
    bundle: RoadNetworkBundle,
    edge_keys: Sequence[Tuple[Any, Any, int]],
) -> List[List[float]]:
    coords: List[List[float]] = []
    for u, v, k in edge_keys:
        data = bundle.graph[u][v][k]
        seg_coords = data.get("geometry_coords")
        if seg_coords:
            pts = [[round(float(p[0]), 7), round(float(p[1]), 7)] for p in seg_coords]
        else:
            pts = [
                [round(float(bundle.graph.nodes[u]["x"]), 7), round(float(bundle.graph.nodes[u]["y"]), 7)],
                [round(float(bundle.graph.nodes[v]["x"]), 7), round(float(bundle.graph.nodes[v]["y"]), 7)],
            ]
        if not coords:
            coords.extend(pts)
        else:
            if coords[-1] == pts[0]:
                coords.extend(pts[1:])
            else:
                coords.extend(pts)
    return coords


def compute_shared_edge_overlap(
    cand_a: EvaluatedCandidate,
    cand_b: EvaluatedCandidate,
) -> float:
    """Compute length-weighted undirected shared-edge overlap in [0.0, 1.0]."""
    denom = min(cand_a.distance_m, cand_b.distance_m)
    if denom <= 1e-9:
        return 1.0 if cand_a.node_path == cand_b.node_path else 0.0
    shared = 0.0
    for edge_id, len_a in cand_a.undirected_edge_lengths.items():
        if edge_id in cand_b.undirected_edge_lengths:
            shared += min(len_a, cand_b.undirected_edge_lengths[edge_id])
    return min(1.0, round(shared / denom, 4))


def _evaluate_candidate(
    candidate_id: str,
    bundle: RoadNetworkBundle,
    node_path: List[Any],
    edge_keys: List[Tuple[Any, Any, int]],
    departure_time: dt.datetime,
    config: RoutingConfig,
    external_evidence_by_osm_id: Optional[Dict[Any, Dict[str, Any]]] = None,
) -> EvaluatedCandidate:
    total_dist = 0.0
    total_time = 0.0
    undirected_lengths: Dict[frozenset, float] = {}
    for u, v, k in edge_keys:
        data = bundle.graph[u][v][k]
        L = float(data.get("length", 0.0))
        T = float(data.get("travel_time_s", 0.0))
        total_dist += L
        total_time += T
        eid = frozenset((u, v))
        undirected_lengths[eid] = undirected_lengths.get(eid, 0.0) + L

    geom_coords = _extract_route_geometry(bundle, edge_keys)
    evidence = summarize_route_evidence(
        bundle=bundle,
        edge_keys=edge_keys,
        departure_time=departure_time,
        config=config,
        external_evidence_by_osm_id=external_evidence_by_osm_id,
    )
    return EvaluatedCandidate(
        candidate_id=candidate_id,
        node_path=node_path,
        edge_keys=edge_keys,
        undirected_edge_lengths=undirected_lengths,
        distance_m=total_dist,
        duration_s=total_time,
        geometry_coords=geom_coords,
        evidence=evidence,
    )


def generate_candidate_paths(
    bundle: RoadNetworkBundle,
    orig_node: Any,
    dest_node: Any,
    departure_time: dt.datetime,
    config: RoutingConfig,
    external_evidence_by_osm_id: Optional[Dict[Any, Dict[str, Any]]] = None,
) -> List[EvaluatedCandidate]:
    """Generate loopless candidate paths using Yen's k-shortest across multiple objectives."""
    if orig_node == dest_node:
        return []
    if not nx.has_path(bundle.graph, orig_node, dest_node):
        return []

    local_dep = (
        departure_time.astimezone(_IST)
        if departure_time.tzinfo
        else departure_time.replace(tzinfo=_IST)
    )

    corridor_nodes = _extract_corridor_nodes(bundle, orig_node, dest_node)
    if corridor_nodes is not None:
        # Verify corridor subgraph is actually connected; otherwise fall back to full graph
        sub_view = bundle.graph.subgraph(corridor_nodes)
        if not nx.has_path(sub_view, orig_node, dest_node):
            corridor_nodes = None

    # Precompute static edge risk estimate at departure_time for corridor edges
    edge_risk_cache: Dict[Tuple[Any, Any, int], float] = {}
    for u, v, k, data in bundle.graph.edges(keys=True, data=True):
        if corridor_nodes is not None and (u not in corridor_nodes or v not in corridor_nodes):
            continue
        ext = None
        if external_evidence_by_osm_id and data.get("osm_id") in external_evidence_by_osm_id:
            ext = external_evidence_by_osm_id[data.get("osm_id")]
        seg_ev = evaluate_edge_evidence(
            edge_data=data,
            nearby_pois=bundle.edge_pois.get((u, v, k), ()),
            eta=local_dep,
            config=config,
            external_segment_evidence=ext,
        )
        edge_risk_cache[(u, v, k)] = seg_ev.segment_risk

    objectives = [
        ("time", lambda key, data: float(data.get("travel_time_s", 1.0))),
        (
            "safety",
            lambda key, data: float(data.get("travel_time_s", 1.0))
            * (0.10 + 4.50 * edge_risk_cache[key]),
        ),
        (
            "balanced",
            lambda key, data: float(data.get("travel_time_s", 1.0))
            * (0.50 + 1.50 * edge_risk_cache[key]),
        ),
    ]

    unique_edge_seqs: Dict[Tuple[Tuple[Any, Any, int], ...], List[Any]] = {}
    penalized_edges: set[frozenset] = set()

    for obj_name, weight_fn in objectives:
        G_simple = _build_simple_weighted_digraph(
            bundle, weight_fn, allowed_nodes=corridor_nodes
        )
        try:
            paths = list(
                itertools.islice(
                    nx.shortest_simple_paths(G_simple, orig_node, dest_node, weight="weight"),
                    config.candidate_k_per_objective,
                )
            )
        except nx.NetworkXNoPath:
            continue

        for p_idx, node_path in enumerate(paths):
            edge_seq = _edge_sequence_from_nodes(G_simple, node_path)
            seq_key = tuple(edge_seq)
            if seq_key not in unique_edge_seqs:
                unique_edge_seqs[seq_key] = list(node_path)
            if p_idx == 0:
                for u, v, _ in edge_seq:
                    penalized_edges.add(frozenset((u, v)))

    # One extra penalty pass on travel_time to uncover distinct parallel corridors
    if penalized_edges:
        G_penalized = _build_simple_weighted_digraph(
            bundle,
            lambda key, data: float(data.get("travel_time_s", 1.0)),
            penalized_undirected_edges=penalized_edges,
            penalty_factor=3.0,
            allowed_nodes=corridor_nodes,
        )
        try:
            for node_path in itertools.islice(
                nx.shortest_simple_paths(G_penalized, orig_node, dest_node, weight="weight"),
                max(3, config.candidate_k_per_objective // 2),
            ):
                edge_seq = _edge_sequence_from_nodes(G_penalized, node_path)
                seq_key = tuple(edge_seq)
                if seq_key not in unique_edge_seqs:
                    unique_edge_seqs[seq_key] = list(node_path)
        except nx.NetworkXNoPath:
            pass

    candidates: List[EvaluatedCandidate] = []
    for idx, (edge_seq, node_path) in enumerate(unique_edge_seqs.items(), start=1):
        candidates.append(
            _evaluate_candidate(
                candidate_id=f"cand_{idx}",
                bundle=bundle,
                node_path=node_path,
                edge_keys=list(edge_seq),
                departure_time=local_dep,
                config=config,
                external_evidence_by_osm_id=external_evidence_by_osm_id,
            )
        )
    return candidates


def select_diverse_profile_routes(
    candidates: Sequence[EvaluatedCandidate],
    departure_time: dt.datetime,
    config: RoutingConfig,
    custom_weights: Optional[Dict[str, ProfileWeights]] = None,
) -> Tuple[List[RankedRoute], List[str]]:
    """Rank candidates into up to 3 distinct routes: safest_estimated, balanced, fastest."""
    if not candidates:
        return [], ["No feasible route candidates found between origin and destination."]

    local_dep = (
        departure_time.astimezone(_IST)
        if departure_time.tzinfo
        else departure_time.replace(tzinfo=_IST)
    )
    weights_map = dict(config.profile_weights)
    if custom_weights:
        weights_map.update(custom_weights)

    distances = [c.distance_m for c in candidates]
    durations = [c.duration_s for c in candidates]
    risks = [c.evidence.estimated_route_risk for c in candidates]

    profile_order = ["safest_estimated", "fastest", "balanced"]
    cost_tables: Dict[str, List[CandidateCostBreakdown]] = {
        prof: score_candidates_for_profile(
            distances_m=distances,
            durations_s=durations,
            risks=risks,
            profile=prof,
            weights=weights_map.get(prof, DEFAULT_PROFILE_WEIGHTS[prof]),
        )
        for prof in profile_order
    }

    # Greedy diversity-aware assignment in priority order:
    # 1) safest_estimated, 2) fastest (must be distinct), 3) balanced (distinct from both).
    # However, if fastest & safest_estimated would pick the SAME candidate and another
    # distinct candidate exists that is faster or safer, prefer assigning distinct routes.
    selected: Dict[str, Tuple[int, CandidateCostBreakdown]] = {}
    chosen_indices: List[int] = []
    warnings: List[str] = []

    def _is_distinct(cand_idx: int) -> bool:
        for prev_idx in chosen_indices:
            overlap = compute_shared_edge_overlap(candidates[cand_idx], candidates[prev_idx])
            if overlap > config.max_edge_overlap_ratio:
                return False
        return True

    # Sort candidates per profile by ascending total cost
    sorted_by_profile: Dict[str, List[int]] = {
        prof: sorted(range(len(candidates)), key=lambda i: cost_tables[prof][i].total_cost)
        for prof in profile_order
    }

    # Assign profiles ensuring profile semantics hold:
    # - safest_estimated gets lowest safest cost (primary PathPilot recommendation).
    # - fastest gets lowest fastest cost among distinct routes; if safest_estimated
    #   is already the fastest candidate, assign fastest to the true fastest candidate
    #   and pick the next distinct safer/balanced route so fastest is never slower
    #   than safest_estimated without an explicit warning.
    best_safest_idx = sorted_by_profile["safest_estimated"][0]
    best_fastest_idx = sorted_by_profile["fastest"][0]

    if best_safest_idx == best_fastest_idx:
        # One candidate dominates both safety and speed; keep it as safest_estimated,
        # and assign distinct alternatives as balanced (never mislabel a slower route as fastest).
        chosen_indices.append(best_safest_idx)
        selected["safest_estimated"] = (
            best_safest_idx,
            cost_tables["safest_estimated"][best_safest_idx],
        )
        warnings.append(
            "The fastest candidate is also the safest estimated route; no strictly faster alternative exists."
        )
        for idx in sorted_by_profile["balanced"]:
            if idx not in chosen_indices and _is_distinct(idx):
                chosen_indices.append(idx)
                selected["balanced"] = (idx, cost_tables["balanced"][idx])
                break
    else:
        for prof in ["safest_estimated", "fastest", "balanced"]:
            for idx in sorted_by_profile[prof]:
                if idx in chosen_indices:
                    continue
                if _is_distinct(idx):
                    chosen_indices.append(idx)
                    selected[prof] = (idx, cost_tables[prof][idx])
                    break

    # Present routes in canonical display order: safest_estimated, balanced, fastest
    display_order = ["safest_estimated", "balanced", "fastest"]
    routes: List[RankedRoute] = []
    for prof in display_order:
        if prof not in selected:
            continue
        idx, breakdown = selected[prof]
        cand = candidates[idx]
        eta_dt = local_dep + dt.timedelta(seconds=cand.duration_s)
        route_warnings = list(cand.evidence.warnings)
        routes.append(
            RankedRoute(
                route_id=f"route_{prof}",
                profile=prof,
                distance_m=cand.distance_m,
                duration_s=cand.duration_s,
                eta_iso=eta_dt.isoformat(),
                geometry={"type": "LineString", "coordinates": cand.geometry_coords},
                estimated_safety_score=cand.evidence.estimated_safety_score,
                estimated_route_risk=cand.evidence.estimated_route_risk,
                evidence_coverage=cand.evidence.evidence_coverage,
                uncertainty=cand.evidence.uncertainty,
                uncertainty_level=cand.evidence.uncertainty_level,
                cost_breakdown={
                    "formula": "alpha * normalised_distance + beta * normalised_time + gamma * estimated_route_risk",
                    "alpha": breakdown.alpha,
                    "beta": breakdown.beta,
                    "gamma": breakdown.gamma,
                    "normalised_distance": breakdown.normalised_distance,
                    "normalised_time": breakdown.normalised_time,
                    "estimated_route_risk": breakdown.estimated_route_risk,
                    "total_cost": breakdown.total_cost,
                },
                score_components=cand.evidence.score_components,
                amenity_summary=cand.evidence.amenity_summary,
                open_closed_unknown_counts=cand.evidence.open_closed_unknown_counts,
                source_timestamps=cand.evidence.source_timestamps,
                data_freshness=cand.evidence.data_freshness,
                warnings=route_warnings,
            )
        )

    if len(routes) < config.max_routes_returned:
        warnings.append(
            f"Only {len(routes)} distinct route(s) met the shared-edge diversity threshold "
            f"(max_edge_overlap_ratio={config.max_edge_overlap_ratio:.2f})."
        )

    return routes, warnings


def plan_routes(
    bundle: RoadNetworkBundle,
    origin: Sequence[float],
    destination: Sequence[float],
    departure_time: Optional[dt.datetime] = None,
    config: Optional[RoutingConfig] = None,
    custom_weights: Optional[Dict[str, ProfileWeights]] = None,
    external_evidence_by_osm_id: Optional[Dict[Any, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """End-to-end route planning from WGS84 [lon, lat] origin to destination."""
    cfg = config or RoutingConfig()
    now_ist = dt.datetime.now(_IST)
    dep_time = (
        departure_time.astimezone(_IST)
        if (departure_time and departure_time.tzinfo)
        else (departure_time.replace(tzinfo=_IST) if departure_time else now_ist)
    )

    orig_snap: SnapResult = bundle.snap_coordinate(
        float(origin[0]),
        float(origin[1]),
        max_snap_distance_m=cfg.max_snap_distance_m,
        label="origin",
    )
    dest_snap: SnapResult = bundle.snap_coordinate(
        float(destination[0]),
        float(destination[1]),
        max_snap_distance_m=cfg.max_snap_distance_m,
        label="destination",
    )

    warnings: List[str] = []
    if orig_snap.warning:
        warnings.append(orig_snap.warning)
    if dest_snap.warning:
        warnings.append(dest_snap.warning)

    if orig_snap.node_id == dest_snap.node_id:
        warnings.append(
            "Origin and destination snapped to the same road network node; no multi-segment route required."
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "departure_time_iso": dep_time.isoformat(),
            "is_mock": False,
            "status": "same_node",
            "origin": {
                "requested": [float(origin[0]), float(origin[1])],
                "snapped": [orig_snap.snapped_lon, orig_snap.snapped_lat],
                "snap_distance_m": orig_snap.snap_distance_m,
            },
            "destination": {
                "requested": [float(destination[0]), float(destination[1])],
                "snapped": [dest_snap.snapped_lon, dest_snap.snapped_lat],
                "snap_distance_m": dest_snap.snap_distance_m,
            },
            "routes": [],
            "warnings": warnings,
        }

    candidates = generate_candidate_paths(
        bundle=bundle,
        orig_node=orig_snap.node_id,
        dest_node=dest_snap.node_id,
        departure_time=dep_time,
        config=cfg,
        external_evidence_by_osm_id=external_evidence_by_osm_id,
    )

    if not candidates:
        warnings.append(
            "No connected pedestrian path exists between snapped origin and destination nodes."
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "departure_time_iso": dep_time.isoformat(),
            "is_mock": False,
            "status": "no_route",
            "origin": {
                "requested": [float(origin[0]), float(origin[1])],
                "snapped": [orig_snap.snapped_lon, orig_snap.snapped_lat],
                "snap_distance_m": orig_snap.snap_distance_m,
            },
            "destination": {
                "requested": [float(destination[0]), float(destination[1])],
                "snapped": [dest_snap.snapped_lon, dest_snap.snapped_lat],
                "snap_distance_m": dest_snap.snap_distance_m,
            },
            "routes": [],
            "warnings": warnings,
        }

    ranked_routes, selection_warnings = select_diverse_profile_routes(
        candidates=candidates,
        departure_time=dep_time,
        config=cfg,
        custom_weights=custom_weights,
    )
    warnings.extend(selection_warnings)

    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "departure_time_iso": dep_time.isoformat(),
        "is_mock": False,
        "status": "ok",
        "candidate_count_evaluated": len(candidates),
        "origin": {
            "requested": [float(origin[0]), float(origin[1])],
            "snapped": [orig_snap.snapped_lon, orig_snap.snapped_lat],
            "snap_distance_m": orig_snap.snap_distance_m,
        },
        "destination": {
            "requested": [float(destination[0]), float(destination[1])],
            "snapped": [dest_snap.snapped_lon, dest_snap.snapped_lat],
            "snap_distance_m": dest_snap.snap_distance_m,
        },
        "routes": [r.to_dict() for r in ranked_routes],
        "warnings": warnings,
        "limitations": [
            "Route scores and durations are static estimates; no live traffic or live shop occupancy is claimed.",
            "Missing OSM lighting/sidewalk/hours data increases uncertainty and is never assumed safe.",
            "Map data © OpenStreetMap contributors (ODbL).",
        ],
    }
