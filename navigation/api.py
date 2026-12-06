"""FastAPI application and routers for PathPilot Navigation, Emergency, and SOS."""

from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from emergency import api as emergency_api
from emergency.resources import EmergencyResourceService
from emergency.sos import SOSService
from navigation.config import ENGINE_VERSION, ProfileWeights, RoutingConfig, SCHEMA_VERSION
from navigation.graph_loader import RoadNetworkBundle, load_kolkata_network
from navigation.router import plan_routes

nav_router = APIRouter(prefix="/api/v1", tags=["navigation"])


class ProfileWeightsInput(BaseModel):
    alpha: float = Field(..., ge=0.0)
    beta: float = Field(..., ge=0.0)
    gamma: float = Field(..., ge=0.0)


class RouteAlternativesRequest(BaseModel):
    origin: List[float] = Field(..., min_length=2, max_length=2, description="WGS84 [longitude, latitude]")
    destination: List[float] = Field(..., min_length=2, max_length=2, description="WGS84 [longitude, latitude]")
    departure_time: Optional[str] = Field(default=None, description="ISO 8601 departure time")
    max_edge_overlap_ratio: Optional[float] = Field(default=None, gt=0.0, le=1.0)
    profile_weights: Optional[Dict[str, ProfileWeightsInput]] = None
    external_segment_evidence: Optional[Dict[str, Dict[str, Any]]] = None


class NavigationContainer:
    """Lazy-loading dependency container so tests can inject toy networks cleanly."""

    def __init__(self, bundle: Optional[RoadNetworkBundle] = None) -> None:
        self._bundle = bundle

    def get_bundle(self) -> RoadNetworkBundle:
        if self._bundle is None:
            self._bundle = load_kolkata_network()
        return self._bundle


_DEFAULT_CONTAINER = NavigationContainer()


def get_network_bundle() -> RoadNetworkBundle:
    return _DEFAULT_CONTAINER.get_bundle()


@nav_router.get("/health")
def get_health(bundle: RoadNetworkBundle = Depends(get_network_bundle)) -> Dict[str, Any]:
    return {
        "status": "ok",
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "is_mock": False,
        "network": {
            "nodes": bundle.graph.number_of_nodes(),
            "edges": bundle.graph.number_of_edges(),
            "pois": len(bundle.pois),
            "bounds_wgs84": list(bundle.bounds_wgs84) if bundle.bounds_wgs84 else None,
            "roads_extraction_date_utc": bundle.roads_metadata.get("extraction_date_utc"),
            "pois_extraction_date_utc": bundle.pois_metadata.get("extraction_date_utc"),
        },
        "warnings": [
            "Route scores and durations are static estimates; no live traffic or shop occupancy is claimed."
        ],
    }


@nav_router.post("/routes/alternatives")
def post_route_alternatives(
    payload: RouteAlternativesRequest,
    bundle: RoadNetworkBundle = Depends(get_network_bundle),
) -> Dict[str, Any]:
    dep_dt: Optional[dt.datetime] = None
    if payload.departure_time:
        try:
            dep_dt = dt.datetime.fromisoformat(payload.departure_time.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid departure_time ISO 8601 string: {payload.departure_time}",
            ) from exc

    cfg = RoutingConfig()
    if payload.max_edge_overlap_ratio is not None:
        cfg.max_edge_overlap_ratio = payload.max_edge_overlap_ratio

    custom_weights: Optional[Dict[str, ProfileWeights]] = None
    if payload.profile_weights:
        custom_weights = {}
        for k, v in payload.profile_weights.items():
            pw = ProfileWeights(alpha=v.alpha, beta=v.beta, gamma=v.gamma)
            try:
                pw.validate()
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            custom_weights[k] = pw

    ext_map: Optional[Dict[Any, Dict[str, Any]]] = None
    if payload.external_segment_evidence:
        ext_map = {}
        for k, v in payload.external_segment_evidence.items():
            ext_map[int(k) if k.isdigit() else k] = v

    try:
        return plan_routes(
            bundle=bundle,
            origin=payload.origin,
            destination=payload.destination,
            departure_time=dep_dt,
            config=cfg,
            custom_weights=custom_weights,
            external_evidence_by_osm_id=ext_map,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def create_app(
    bundle: Optional[RoadNetworkBundle] = None,
    resource_service: Optional[EmergencyResourceService] = None,
    sos_service: Optional[SOSService] = None,
) -> FastAPI:
    """Create configured FastAPI app; accepts dependency overrides for toy-graph tests."""
    fastapi_app = FastAPI(
        title="PathPilot Navigation, Emergency & SOS API",
        version=SCHEMA_VERSION,
        description=(
            "Kolkata-first route alternatives, verified emergency resource lookup, "
            "and user-confirmed SOS service for PathPilot."
        ),
    )

    container = NavigationContainer(bundle=bundle)
    res_svc = resource_service or (
        EmergencyResourceService(pois=bundle.pois) if bundle is not None else None
    )
    sos_svc = sos_service or (SOSService(resource_service=res_svc) if res_svc is not None else None)

    if bundle is not None:
        fastapi_app.dependency_overrides[get_network_bundle] = container.get_bundle
    if res_svc is not None:
        fastapi_app.dependency_overrides[emergency_api.get_resource_service] = lambda: res_svc
    if sos_svc is not None:
        fastapi_app.dependency_overrides[emergency_api.get_sos_service] = lambda: sos_svc

    fastapi_app.include_router(nav_router)
    fastapi_app.include_router(emergency_api.router)
    return fastapi_app


app = create_app()
