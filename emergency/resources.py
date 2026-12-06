"""Verified emergency resources lookup combining OSM POIs and official Kolkata helplines.

Strict truthfulness rules (PathPilot Handbook Sections 4, 9, 15):
- Emergency POIs come strictly from Amisa's verified OSM extract.
- Official helplines come strictly from verified government/Kolkata Police sources.
- NEVER invent contact phone numbers or opening status: missing phone stays `null`,
  missing/unparseable opening_hours stays `"unknown"`.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence
from zoneinfo import ZoneInfo

import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree

from navigation.config import (
    DEFAULT_POIS_GEOJSON,
    DEFAULT_POIS_METADATA,
    KOLKATA_METRIC_CRS,
    KOLKATA_TIMEZONE,
    SCHEMA_VERSION,
    WGS84_CRS,
)
from navigation.graph_loader import PoiRecord, load_pois_from_geojson
from navigation.opening_hours import evaluate_opening_hours

_IST = ZoneInfo(KOLKATA_TIMEZONE)
_TO_METRIC = Transformer.from_crs(WGS84_CRS, KOLKATA_METRIC_CRS, always_xy=True)

DEFAULT_HELPLINES_PATH = (
    Path(__file__).resolve().parent / "data" / "kolkata_official_helplines.json"
)
EMERGENCY_POI_CATEGORIES = ("police", "hospital", "clinic", "pharmacy")


class EmergencyResourceService:
    """Lookup service for verified official helplines and nearby OSM emergency POIs."""

    def __init__(
        self,
        pois: Optional[Sequence[PoiRecord]] = None,
        pois_path: Path = DEFAULT_POIS_GEOJSON,
        pois_metadata_path: Path = DEFAULT_POIS_METADATA,
        helplines_path: Path = DEFAULT_HELPLINES_PATH,
    ) -> None:
        if pois is not None:
            all_pois = list(pois)
        elif pois_path.is_file():
            all_pois = load_pois_from_geojson(pois_path)
        else:
            all_pois = []

        self.emergency_pois: List[PoiRecord] = [
            p for p in all_pois if p.poi_category in EMERGENCY_POI_CATEGORIES
        ]
        self.all_pois: List[PoiRecord] = all_pois

        if pois_metadata_path.is_file():
            self.pois_metadata: Dict[str, Any] = json.loads(
                pois_metadata_path.read_text(encoding="utf-8")
            )
        else:
            self.pois_metadata = {}

        if helplines_path.is_file():
            self.helplines_doc: Dict[str, Any] = json.loads(
                helplines_path.read_text(encoding="utf-8")
            )
        else:
            self.helplines_doc = {"helplines": [], "sources": []}

        if self.emergency_pois:
            lons = np.array([p.lon for p in self.emergency_pois], dtype=float)
            lats = np.array([p.lat for p in self.emergency_pois], dtype=float)
            mx, my = _TO_METRIC.transform(lons, lats)
            self._poi_tree: Optional[cKDTree] = cKDTree(np.column_stack([mx, my]))
        else:
            self._poi_tree = None

        if self.all_pois:
            alons = np.array([p.lon for p in self.all_pois], dtype=float)
            alats = np.array([p.lat for p in self.all_pois], dtype=float)
            amx, amy = _TO_METRIC.transform(alons, alats)
            self._all_tree: Optional[cKDTree] = cKDTree(np.column_stack([amx, amy]))
        else:
            self._all_tree = None

    def get_official_helplines(
        self,
        categories: Optional[Iterable[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Return verified official emergency helplines without altering numbers."""
        helplines = list(self.helplines_doc.get("helplines", []))
        if categories is not None:
            allowed = set(categories)
            helplines = [h for h in helplines if h.get("category") in allowed]
        return helplines

    def find_nearby_emergency_facilities(
        self,
        lon: float,
        lat: float,
        radius_m: float = 3000.0,
        limit_per_category: int = 5,
        categories: Optional[Sequence[str]] = None,
        at_time: Optional[dt.datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Find nearest verified OSM police/hospital/clinic/pharmacy facilities."""
        if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
            raise ValueError(f"Invalid WGS84 coordinates: [{lon}, {lat}]")
        if self._poi_tree is None or not self.emergency_pois:
            return []

        local_dt = (
            at_time.astimezone(_IST)
            if (at_time and at_time.tzinfo)
            else (at_time.replace(tzinfo=_IST) if at_time else dt.datetime.now(_IST))
        )
        allowed = set(categories) if categories else set(EMERGENCY_POI_CATEGORIES)
        mx, my = _TO_METRIC.transform(lon, lat)
        indices = self._poi_tree.query_ball_point([mx, my], r=radius_m)

        # Compute exact metric distances in EPSG:32645 and sort ascending
        candidates: List[tuple[float, PoiRecord]] = []
        for idx in indices:
            poi = self.emergency_pois[int(idx)]
            if poi.poi_category not in allowed:
                continue
            pmx, pmy = _TO_METRIC.transform(poi.lon, poi.lat)
            dist_m = float(((pmx - mx) ** 2 + (pmy - my) ** 2) ** 0.5)
            candidates.append((dist_m, poi))

        candidates.sort(key=lambda pair: pair[0])

        per_cat_counts: Dict[str, int] = {}
        results: List[Dict[str, Any]] = []
        for dist_m, poi in candidates:
            cnt = per_cat_counts.get(poi.poi_category, 0)
            if cnt >= limit_per_category:
                continue
            per_cat_counts[poi.poi_category] = cnt + 1
            ev = evaluate_opening_hours(poi.opening_hours, at_time=local_dt)
            results.append(
                {
                    "resource_id": poi.poi_id,
                    "osm_id": poi.osm_id,
                    "osm_type": poi.osm_type,
                    "category": poi.poi_category,
                    "name": poi.name,
                    "coordinates": [round(poi.lon, 7), round(poi.lat, 7)],
                    "distance_m": round(dist_m, 1),
                    "phone": poi.phone,  # explicit null if unmapped in OSM
                    "opening_hours_raw": poi.opening_hours,
                    "opening_status": ev.status,
                    "schedule_basis": ev.schedule_basis,
                    "operator": poi.operator,
                    "addr_street": poi.addr_street,
                    "addr_postcode": poi.addr_postcode,
                    "website": poi.website,
                    "osm_timestamp": poi.timestamp,
                    "source": "OpenStreetMap (ODbL)",
                }
            )
        return results

    def find_nearby_places(
        self,
        lon: float,
        lat: float,
        radius_m: float = 500.0,
        categories: Optional[Sequence[str]] = None,
        limit: int = 50,
        at_time: Optional[dt.datetime] = None,
    ) -> Dict[str, Any]:
        """Find nearby mapped POIs (for `/api/v1/places/nearby`) with ETA opening status."""
        if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
            raise ValueError(f"Invalid WGS84 coordinates: [{lon}, {lat}]")

        local_dt = (
            at_time.astimezone(_IST)
            if (at_time and at_time.tzinfo)
            else (at_time.replace(tzinfo=_IST) if at_time else dt.datetime.now(_IST))
        )
        places: List[Dict[str, Any]] = []
        if self._all_tree is not None and self.all_pois:
            mx, my = _TO_METRIC.transform(lon, lat)
            indices = self._all_tree.query_ball_point([mx, my], r=radius_m)
            allowed = set(categories) if categories else None
            matched: List[tuple[float, PoiRecord]] = []
            for idx in indices:
                poi = self.all_pois[int(idx)]
                if allowed is not None and poi.poi_category not in allowed:
                    continue
                pmx, pmy = _TO_METRIC.transform(poi.lon, poi.lat)
                dist_m = float(((pmx - mx) ** 2 + (pmy - my) ** 2) ** 0.5)
                matched.append((dist_m, poi))
            matched.sort(key=lambda pair: pair[0])

            for dist_m, poi in matched[:limit]:
                ev = evaluate_opening_hours(poi.opening_hours, at_time=local_dt)
                places.append(
                    {
                        "poi_id": poi.poi_id,
                        "osm_id": poi.osm_id,
                        "osm_type": poi.osm_type,
                        "category": poi.poi_category,
                        "name": poi.name,
                        "coordinates": [round(poi.lon, 7), round(poi.lat, 7)],
                        "distance_m": round(dist_m, 1),
                        "phone": poi.phone,
                        "opening_hours_raw": poi.opening_hours,
                        "opening_status": ev.status,
                        "schedule_basis": ev.schedule_basis,
                        "operator": poi.operator,
                    }
                )

        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "evaluated_at_iso": local_dt.isoformat(),
            "is_mock": False,
            "query": {
                "coordinates": [lon, lat],
                "radius_m": radius_m,
                "categories": list(categories) if categories else None,
            },
            "count": len(places),
            "places": places,
            "source_timestamps": {
                "pois_extraction_date_utc": self.pois_metadata.get("extraction_date_utc"),
                "pois_osm_replication_utc": (
                    (self.pois_metadata.get("sources") or {})
                    .get("osm_pbf", {})
                    .get("osmosis_replication_timestamp_utc")
                ),
            },
            "warnings": [
                "Opening status is evaluated from listed OSM opening_hours schedules, not live confirmation; missing/unparseable hours are labelled 'unknown'."
            ],
        }

    def lookup_emergency_resources(
        self,
        lon: float,
        lat: float,
        radius_m: float = 3000.0,
        limit_per_category: int = 5,
        at_time: Optional[dt.datetime] = None,
    ) -> Dict[str, Any]:
        """Return both verified official helplines and nearest mapped emergency facilities."""
        local_dt = (
            at_time.astimezone(_IST)
            if (at_time and at_time.tzinfo)
            else (at_time.replace(tzinfo=_IST) if at_time else dt.datetime.now(_IST))
        )
        facilities = self.find_nearby_emergency_facilities(
            lon=lon,
            lat=lat,
            radius_m=radius_m,
            limit_per_category=limit_per_category,
            at_time=local_dt,
        )
        helplines = self.get_official_helplines()

        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "evaluated_at_iso": local_dt.isoformat(),
            "is_mock": False,
            "query": {"coordinates": [lon, lat], "radius_m": radius_m},
            "official_helplines": helplines,
            "nearby_facilities": facilities,
            "source_attribution": [
                "Map data © OpenStreetMap contributors (ODbL)",
                "Kolkata Police Official Portal (https://kolkatapolice.gov.in/)",
                "Government of India ERSS-112 & WCD Mission Shakti (181)",
            ],
            "warnings": [
                "Missing phone numbers remain null and missing hours remain 'unknown'; PathPilot never invents emergency contact details or live operational status.",
                "Proximity to a facility does not guarantee staffing, bed availability, or immediate response.",
            ],
        }
