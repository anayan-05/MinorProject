"""Segment and route safety evidence, coverage, uncertainty, and freshness.

Keeps score, evidence coverage, uncertainty, and data freshness strictly separate
(PathPilot Handbook Sections 4 & 9). Missing evidence is NEVER treated as safe.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from navigation.config import (
    ACTIVE_COMMERCIAL_CATEGORIES,
    ESSENTIAL_AMENITY_CATEGORIES,
    KOLKATA_TIMEZONE,
    RoutingConfig,
)
from navigation.graph_loader import PoiRecord, RoadNetworkBundle
from navigation.opening_hours import evaluate_opening_hours

_IST = ZoneInfo(KOLKATA_TIMEZONE)


@dataclass
class SegmentEvidence:
    """Explainable evidence and risk breakdown for a single directed road segment."""

    way_key: str
    length_m: float
    travel_time_s: float
    highway: Optional[str]
    lit_status: str  # "yes" | "limited" | "no" | "unknown"
    sidewalk_status: str  # "present" | "none" | "unknown"
    surface_status: str  # "paved" | "unpaved" | "unknown"
    essential_total: int
    essential_reported_open: int
    essential_reported_closed: int
    essential_unknown_hours: int
    commercial_total: int
    commercial_reported_open: int
    commercial_reported_closed: int
    commercial_unknown_hours: int
    segment_risk: float  # [0.0, 1.0], higher = higher estimated risk / missing evidence
    evidence_coverage: float  # [0.0, 1.0], share of evidence dimensions mapped
    uncertainty: float  # [0.0, 1.0]
    warnings: List[str] = field(default_factory=list)


@dataclass
class RouteEvidenceSummary:
    """Aggregated route-level evidence keeping score, coverage, uncertainty, freshness separate."""

    estimated_route_risk: float  # [0.0, 1.0]
    estimated_safety_score: Optional[float]  # [0.0, 1.0], null if zero evidence
    evidence_coverage: float  # [0.0, 1.0]
    uncertainty: float  # [0.0, 1.0]
    uncertainty_level: str  # "low" | "medium" | "high"
    score_components: Dict[str, Any]
    amenity_summary: Dict[str, Any]
    open_closed_unknown_counts: Dict[str, int]
    source_timestamps: Dict[str, Any]
    data_freshness: Dict[str, Any]
    warnings: List[str]


def _classify_lit(lit: Optional[str]) -> str:
    if not lit:
        return "unknown"
    val = str(lit).strip().lower()
    if val in {"yes", "24/7", "automatic"}:
        return "yes"
    if val in {"limited", "sunset-sunrise", "dusk-dawn"}:
        return "limited"
    if val in {"no", "disused"}:
        return "no"
    return "unknown"


def _classify_sidewalk(sidewalk: Optional[str], highway: Optional[str]) -> str:
    if sidewalk:
        val = str(sidewalk).strip().lower()
        if val in {"both", "left", "right", "yes", "separate"}:
            return "present"
        if val in {"no", "none"}:
            return "none"
    if highway in {"footway", "pedestrian", "living_street"}:
        return "present"
    return "unknown"


def _classify_surface(surface: Optional[str]) -> str:
    if not surface:
        return "unknown"
    val = str(surface).strip().lower()
    if val in {"asphalt", "paved", "concrete", "paving_stones", "sett", "cobblestone"}:
        return "paved"
    if val in {"unpaved", "dirt", "ground", "earth", "mud", "sand", "gravel", "compacted"}:
        return "unpaved"
    return "unknown"


def _is_nighttime_ist(local_dt: dt.datetime) -> bool:
    """Conservative evening/night window in Kolkata (18:00 to 05:59 IST)."""
    return local_dt.hour >= 18 or local_dt.hour < 6


def evaluate_edge_evidence(
    edge_data: Dict[str, Any],
    nearby_pois: Sequence[PoiRecord],
    eta: dt.datetime,
    config: RoutingConfig,
    external_segment_evidence: Optional[Dict[str, Any]] = None,
) -> SegmentEvidence:
    """Compute explainable evidence and risk for a road segment at a specific ETA.

    `external_segment_evidence` optionally supplies Amisa's VIIRS/geospatial or
    Anayan's review perception modifiers keyed by way/osm_id without overwriting
    OSM provenance.
    """
    local_eta = eta.astimezone(_IST) if eta.tzinfo else eta.replace(tzinfo=_IST)
    is_night = _is_nighttime_ist(local_eta)

    highway = edge_data.get("highway")
    lit_status = _classify_lit(edge_data.get("lit"))
    sidewalk_status = _classify_sidewalk(edge_data.get("sidewalk"), highway)
    surface_status = _classify_surface(edge_data.get("surface"))

    ess_open = ess_closed = ess_unknown = 0
    com_open = com_closed = com_unknown = 0
    seen_pois: set[str] = set()

    for poi in nearby_pois:
        if poi.poi_id in seen_pois:
            continue
        seen_pois.add(poi.poi_id)
        ev = evaluate_opening_hours(poi.opening_hours, at_time=local_eta)
        if poi.poi_category in ESSENTIAL_AMENITY_CATEGORIES:
            if ev.status == "reported_open":
                ess_open += 1
            elif ev.status == "reported_closed":
                ess_closed += 1
            else:
                ess_unknown += 1
        elif poi.poi_category in ACTIVE_COMMERCIAL_CATEGORIES:
            if ev.status == "reported_open":
                com_open += 1
            elif ev.status == "reported_closed":
                com_closed += 1
            else:
                com_unknown += 1

    ess_total = ess_open + ess_closed + ess_unknown
    com_total = com_open + com_closed + com_unknown
    total_pois = ess_total + com_total

    # Evidence coverage across 4 independent geospatial signals:
    # (1) lit mapped, (2) sidewalk/pedestrian class mapped, (3) surface mapped, (4) nearby POIs mapped
    mapped_dims = 0
    if lit_status != "unknown":
        mapped_dims += 1
    if sidewalk_status != "unknown":
        mapped_dims += 1
    if surface_status != "unknown":
        mapped_dims += 1
    if total_pois > 0:
        mapped_dims += 1
    evidence_coverage = round(mapped_dims / 4.0, 4)

    # Risk calculation starts from conservative baseline (missing is NOT safe).
    risk = config.missing_evidence_risk_prior

    # Lighting adjustment (stronger at night)
    lit_weight = 1.0 if is_night else 0.4
    if lit_status == "yes":
        risk -= 0.18 * lit_weight
    elif lit_status == "limited":
        risk -= 0.05 * lit_weight
    elif lit_status == "no":
        risk += 0.22 * lit_weight

    # Pedestrian infrastructure & road-class context
    if sidewalk_status == "present":
        risk -= 0.08
    elif sidewalk_status == "none" and highway in {"primary", "trunk", "secondary"}:
        risk += 0.12

    if surface_status == "unpaved":
        risk += 0.07
    elif surface_status == "paved":
        risk -= 0.03

    if highway in {"track", "path", "steps", "bridleway"}:
        risk += 0.10 if is_night else 0.04
    elif highway in {"primary", "secondary", "tertiary", "pedestrian", "living_street"}:
        risk -= 0.04

    # Essential amenities & commercial activity reported open at ETA reduce estimated risk;
    # POIs with unknown opening hours give only a tiny presence signal and add uncertainty.
    if ess_open > 0:
        risk -= min(0.24, 0.12 + 0.04 * (ess_open - 1))
    elif ess_unknown > 0:
        risk -= min(0.05, 0.02 * ess_unknown)

    if com_open > 0:
        risk -= min(0.14, 0.06 + 0.02 * (com_open - 1))
    elif com_unknown > 0:
        risk -= min(0.03, 0.01 * com_unknown)

    # Optional external geospatial/review modifier from Amisa/Anayan contracts
    warnings: List[str] = []
    if external_segment_evidence:
        ext_risk_delta = external_segment_evidence.get("risk_delta")
        if isinstance(ext_risk_delta, (int, float)):
            risk += float(ext_risk_delta)

    if lit_status == "no" and is_night:
        warnings.append("Segment tagged lit=no during evening/night ETA.")
    if highway in {"track", "path", "steps"} and is_night:
        warnings.append(f"Unpaved/isolated highway={highway} segment during night ETA.")

    segment_risk = round(min(1.0, max(0.05, risk)), 4)

    # Uncertainty reflects missing tags + unmapped POI opening hours
    unknown_hours_ratio = (
        (ess_unknown + com_unknown) / total_pois if total_pois > 0 else 1.0
    )
    uncertainty = round(
        min(1.0, max(0.05, 0.65 * (1.0 - evidence_coverage) + 0.35 * unknown_hours_ratio)),
        4,
    )

    return SegmentEvidence(
        way_key=str(edge_data.get("way_key", "")),
        length_m=float(edge_data.get("length", 0.0)),
        travel_time_s=float(edge_data.get("travel_time_s", 0.0)),
        highway=str(highway) if highway is not None else None,
        lit_status=lit_status,
        sidewalk_status=sidewalk_status,
        surface_status=surface_status,
        essential_total=ess_total,
        essential_reported_open=ess_open,
        essential_reported_closed=ess_closed,
        essential_unknown_hours=ess_unknown,
        commercial_total=com_total,
        commercial_reported_open=com_open,
        commercial_reported_closed=com_closed,
        commercial_unknown_hours=com_unknown,
        segment_risk=segment_risk,
        evidence_coverage=evidence_coverage,
        uncertainty=uncertainty,
        warnings=warnings,
    )


def summarize_route_evidence(
    bundle: RoadNetworkBundle,
    edge_keys: Sequence[Tuple[Any, Any, int]],
    departure_time: dt.datetime,
    config: RoutingConfig,
    external_evidence_by_osm_id: Optional[Dict[Any, Dict[str, Any]]] = None,
) -> RouteEvidenceSummary:
    """Aggregate segment evidence along a route, computing POI opening status at segment ETA."""
    local_dep = (
        departure_time.astimezone(_IST)
        if departure_time.tzinfo
        else departure_time.replace(tzinfo=_IST)
    )

    total_len = 0.0
    weighted_risk = 0.0
    weighted_cov = 0.0
    weighted_unc = 0.0
    lit_yes_len = 0.0
    lit_no_len = 0.0
    lit_unknown_len = 0.0
    sidewalk_len = 0.0
    elapsed_s = 0.0

    # Deduplicate POIs across the whole route so a corner shop isn't counted 5 times
    route_pois: Dict[str, Tuple[PoiRecord, dt.datetime]] = {}
    segment_warnings: List[str] = []

    for edge_key in edge_keys:
        u, v, k = edge_key
        edge_data = bundle.graph[u][v][k]
        seg_time_s = float(edge_data.get("travel_time_s", 0.0))
        seg_eta = local_dep + dt.timedelta(seconds=elapsed_s + 0.5 * seg_time_s)
        elapsed_s += seg_time_s

        nearby = bundle.edge_pois.get(edge_key, ())
        for poi in nearby:
            if poi.poi_id not in route_pois:
                route_pois[poi.poi_id] = (poi, seg_eta)

        ext = None
        if external_evidence_by_osm_id and edge_data.get("osm_id") in external_evidence_by_osm_id:
            ext = external_evidence_by_osm_id[edge_data.get("osm_id")]

        seg_ev = evaluate_edge_evidence(
            edge_data=edge_data,
            nearby_pois=nearby,
            eta=seg_eta,
            config=config,
            external_segment_evidence=ext,
        )
        L = max(seg_ev.length_m, 1.0)
        total_len += L
        weighted_risk += seg_ev.segment_risk * L
        weighted_cov += seg_ev.evidence_coverage * L
        weighted_unc += seg_ev.uncertainty * L
        if seg_ev.lit_status == "yes":
            lit_yes_len += L
        elif seg_ev.lit_status == "no":
            lit_no_len += L
        else:
            lit_unknown_len += L
        if seg_ev.sidewalk_status == "present":
            sidewalk_len += L
        for w in seg_ev.warnings:
            if w not in segment_warnings:
                segment_warnings.append(w)

    if total_len <= 0.0:
        total_len = 1.0

    estimated_route_risk = round(weighted_risk / total_len, 4)
    evidence_coverage = round(weighted_cov / total_len, 4)
    uncertainty = round(weighted_unc / total_len, 4)

    # Evaluate unique route POIs at their encounter ETA
    open_count = closed_count = unknown_count = 0
    ess_by_cat: Dict[str, int] = {c: 0 for c in sorted(ESSENTIAL_AMENITY_CATEGORIES)}
    com_by_cat: Dict[str, int] = {c: 0 for c in sorted(ACTIVE_COMMERCIAL_CATEGORIES)}
    ess_open_count = com_open_count = 0

    for poi, poi_eta in route_pois.values():
        ev = evaluate_opening_hours(poi.opening_hours, at_time=poi_eta)
        if ev.status == "reported_open":
            open_count += 1
        elif ev.status == "reported_closed":
            closed_count += 1
        else:
            unknown_count += 1

        if poi.poi_category in ess_by_cat:
            ess_by_cat[poi.poi_category] += 1
            if ev.status == "reported_open":
                ess_open_count += 1
        elif poi.poi_category in com_by_cat:
            com_by_cat[poi.poi_category] += 1
            if ev.status == "reported_open":
                com_open_count += 1

    # Estimated safety score is null ONLY if zero evidence exists across both OSM tags and POIs
    has_any_evidence = evidence_coverage > 0.0 or len(route_pois) > 0
    estimated_safety_score: Optional[float] = (
        round(max(0.0, min(1.0, 1.0 - estimated_route_risk)), 4)
        if has_any_evidence
        else None
    )

    if uncertainty >= 0.65:
        uncertainty_level = "high"
    elif uncertainty >= 0.35:
        uncertainty_level = "medium"
    else:
        uncertainty_level = "low"

    source_timestamps = _extract_source_timestamps(bundle)
    data_freshness = _evaluate_freshness(
        source_timestamps=source_timestamps,
        reference_time=local_dep,
        stale_days=config.stale_data_threshold_days,
    )

    warnings = list(segment_warnings)
    warnings.append(
        "Travel time uses static documented pedestrian road-class speeds (no live traffic feed)."
    )
    if unknown_count > 0:
        warnings.append(
            f"{unknown_count} nearby POI(s) have missing/unparseable opening_hours (status='unknown', not assumed open or closed)."
        )
    if open_count > 0:
        warnings.append(
            f"{open_count} nearby POI(s) are reported open based on listed OSM schedules (not live confirmation)."
        )
    if evidence_coverage < 0.35:
        warnings.append(
            f"Low geospatial tag/POI coverage ({evidence_coverage:.0%}); missing evidence increases uncertainty and does not imply safety."
        )
    if data_freshness.get("is_stale"):
        warnings.append(
            f"Underlying OSM extract may be stale ({data_freshness.get('age_days')} days old)."
        )

    return RouteEvidenceSummary(
        estimated_route_risk=estimated_route_risk,
        estimated_safety_score=estimated_safety_score,
        evidence_coverage=evidence_coverage,
        uncertainty=uncertainty,
        uncertainty_level=uncertainty_level,
        score_components={
            "lit_yes_share": round(lit_yes_len / total_len, 4),
            "lit_no_share": round(lit_no_len / total_len, 4),
            "lit_unknown_share": round(lit_unknown_len / total_len, 4),
            "sidewalk_or_pedestrian_share": round(sidewalk_len / total_len, 4),
            "essential_amenities_total": sum(ess_by_cat.values()),
            "essential_amenities_reported_open_at_eta": ess_open_count,
            "commercial_pois_total": sum(com_by_cat.values()),
            "commercial_pois_reported_open_at_eta": com_open_count,
        },
        amenity_summary={
            "total_nearby_pois": len(route_pois),
            "essential_by_category": ess_by_cat,
            "commercial_by_category": com_by_cat,
            "schedule_basis": "osm_listed_schedule_not_live",
        },
        open_closed_unknown_counts={
            "reported_open": open_count,
            "reported_closed": closed_count,
            "unknown": unknown_count,
        },
        source_timestamps=source_timestamps,
        data_freshness=data_freshness,
        warnings=warnings,
    )


def _extract_source_timestamps(bundle: RoadNetworkBundle) -> Dict[str, Any]:
    roads_osm = (bundle.roads_metadata.get("sources") or {}).get("osm_pbf") or {}
    pois_osm = (bundle.pois_metadata.get("sources") or {}).get("osm_pbf") or {}
    return {
        "roads_extraction_date_utc": bundle.roads_metadata.get("extraction_date_utc"),
        "roads_osm_replication_utc": roads_osm.get("osmosis_replication_timestamp_utc"),
        "pois_extraction_date_utc": bundle.pois_metadata.get("extraction_date_utc"),
        "pois_osm_replication_utc": pois_osm.get("osmosis_replication_timestamp_utc"),
    }


def _evaluate_freshness(
    source_timestamps: Dict[str, Any],
    reference_time: dt.datetime,
    stale_days: int,
) -> Dict[str, Any]:
    ts_str = (
        source_timestamps.get("roads_osm_replication_utc")
        or source_timestamps.get("roads_extraction_date_utc")
    )
    if not ts_str:
        return {"age_days": None, "is_stale": None, "status": "unknown"}
    try:
        parsed = dt.datetime.fromisoformat(str(ts_str).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        age = (reference_time.astimezone(dt.timezone.utc) - parsed).days
        return {
            "age_days": max(0, age),
            "is_stale": age > stale_days,
            "status": "stale" if age > stale_days else "recent",
        }
    except ValueError:
        return {"age_days": None, "is_stale": None, "status": "unknown"}
