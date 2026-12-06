"""Configuration, documented walking-speed assumptions, and profile weights."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict

SCHEMA_VERSION = "1.0.0"
ENGINE_VERSION = "pathpilot-nav-v1.0.0"

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROADS_GEOJSON = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pedestrian_roads.geojson"
)
DEFAULT_ROADS_METADATA = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pedestrian_roads.metadata.json"
)
DEFAULT_POIS_GEOJSON = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pois.geojson"
)
DEFAULT_POIS_METADATA = (
    REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pois.metadata.json"
)

KOLKATA_METRIC_CRS = "EPSG:32645"
WGS84_CRS = "EPSG:4326"
KOLKATA_TIMEZONE = "Asia/Kolkata"

# Documented pedestrian walking speeds (m/s) by OSM highway class.
# No live traffic feed is claimed; these are static pedestrian estimates.
WALKING_SPEED_MPS_BY_HIGHWAY: Dict[str, float] = {
    "pedestrian": 1.38,
    "footway": 1.35,
    "living_street": 1.35,
    "residential": 1.32,
    "service": 1.28,
    "unclassified": 1.28,
    "tertiary": 1.25,
    "tertiary_link": 1.22,
    "secondary": 1.20,  # slightly slower effective speed due to arterial crossings
    "secondary_link": 1.18,
    "primary": 1.15,
    "primary_link": 1.15,
    "trunk": 1.10,
    "trunk_link": 1.10,
    "path": 1.15,
    "track": 1.05,
    "bridleway": 1.05,
    "steps": 0.85,
}
DEFAULT_WALKING_SPEED_MPS = 1.25

# Essential safety/support amenity categories from Amisa's POI schema
ESSENTIAL_AMENITY_CATEGORIES = frozenset(
    {"police", "hospital", "clinic", "pharmacy", "bus_stop", "metro_station"}
)
ACTIVE_COMMERCIAL_CATEGORIES = frozenset({"shop", "restaurant"})
ALL_POI_CATEGORIES = ESSENTIAL_AMENITY_CATEGORIES | ACTIVE_COMMERCIAL_CATEGORIES

RESTRICTED_ACCESS_VALUES = frozenset({"no", "private", "military"})
ALLOWED_FOOT_OVERRIDES = frozenset({"yes", "designated", "permissive"})


@dataclass(frozen=True)
class ProfileWeights:
    """Weights for conceptual cost C(route) = alpha*d_norm + beta*t_norm + gamma*risk."""

    alpha: float
    beta: float
    gamma: float

    def validate(self) -> None:
        if min(self.alpha, self.beta, self.gamma) < 0:
            raise ValueError("Profile weights must be non-negative.")
        total = self.alpha + self.beta + self.gamma
        if total <= 0:
            raise ValueError("Sum of profile weights must be positive.")


DEFAULT_PROFILE_WEIGHTS: Dict[str, ProfileWeights] = {
    "safest_estimated": ProfileWeights(alpha=0.10, beta=0.15, gamma=0.75),
    "balanced": ProfileWeights(alpha=0.25, beta=0.35, gamma=0.40),
    "fastest": ProfileWeights(alpha=0.15, beta=0.80, gamma=0.05),
}


@dataclass
class RoutingConfig:
    """Configurable routing, snapping, diversity, and cost parameters."""

    profile_weights: Dict[str, ProfileWeights] = field(
        default_factory=lambda: dict(DEFAULT_PROFILE_WEIGHTS)
    )
    candidate_k_per_objective: int = 3
    max_routes_returned: int = 3
    max_edge_overlap_ratio: float = 0.70
    max_snap_distance_m: float = 750.0
    poi_attachment_radius_m: float = 100.0
    exclude_restricted_access: bool = True
    stale_data_threshold_days: int = 90
    default_walking_speed_mps: float = DEFAULT_WALKING_SPEED_MPS
    # Baseline risk assigned when a segment has NO lighting/sidewalk/POI evidence.
    # High missing-evidence baseline ensures missing data is NOT treated as safe.
    missing_evidence_risk_prior: float = 0.62
