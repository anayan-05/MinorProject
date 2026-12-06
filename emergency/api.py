"""FastAPI router for Emergency Resources and User-Confirmed SOS endpoints."""

from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from emergency.resources import EmergencyResourceService
from emergency.sos import SOSService

router = APIRouter(prefix="/api/v1", tags=["emergency", "sos"])

_DEFAULT_RESOURCE_SERVICE: Optional[EmergencyResourceService] = None
_DEFAULT_SOS_SERVICE: Optional[SOSService] = None


def get_resource_service() -> EmergencyResourceService:
    global _DEFAULT_RESOURCE_SERVICE
    if _DEFAULT_RESOURCE_SERVICE is None:
        _DEFAULT_RESOURCE_SERVICE = EmergencyResourceService()
    return _DEFAULT_RESOURCE_SERVICE


def get_sos_service() -> SOSService:
    global _DEFAULT_SOS_SERVICE
    if _DEFAULT_SOS_SERVICE is None:
        _DEFAULT_SOS_SERVICE = SOSService(resource_service=get_resource_service())
    return _DEFAULT_SOS_SERVICE


class SOSRecipient(BaseModel):
    name: str = Field(..., min_length=1)
    channel: str = Field(default="sms")
    contact: str = Field(..., min_length=1)


class SOSPreviewRequest(BaseModel):
    coordinates: List[float] = Field(..., min_length=2, max_length=2, description="WGS84 [longitude, latitude]")
    recipients: List[SOSRecipient] = Field(..., min_length=1)
    mode: str = Field(default="test", description="'test' or 'share'")
    note: Optional[str] = None
    trigger_source: str = Field(default="user_manual")
    auto_triggered: bool = Field(default=False)


class SOSConfirmRequest(BaseModel):
    preview_id: str = Field(..., min_length=1)
    user_confirmed: bool
    acknowledged_preview: bool = Field(default=True)
    trigger_source: str = Field(default="user_manual")
    auto_triggered: bool = Field(default=False)
    simulate_failure: bool = Field(default=False)


class SOSCancelRequest(BaseModel):
    preview_id: str = Field(..., min_length=1)
    reason: Optional[str] = None


def _parse_optional_iso(ts: Optional[str]) -> Optional[dt.datetime]:
    if not ts:
        return None
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid ISO 8601 timestamp: {ts}") from exc


@router.get("/places/nearby")
def get_nearby_places(
    lon: float = Query(..., ge=-180.0, le=180.0, description="WGS84 longitude"),
    lat: float = Query(..., ge=-90.0, le=90.0, description="WGS84 latitude"),
    radius_m: float = Query(default=500.0, gt=0.0, le=10000.0),
    categories: Optional[str] = Query(default=None, description="Comma-separated POI categories"),
    limit: int = Query(default=50, ge=1, le=200),
    at_time: Optional[str] = Query(default=None, description="ISO 8601 evaluation timestamp"),
    svc: EmergencyResourceService = Depends(get_resource_service),
) -> Dict[str, Any]:
    parsed_dt = _parse_optional_iso(at_time)
    cat_list = (
        [c.strip() for c in categories.split(",") if c.strip()]
        if categories
        else None
    )
    return svc.find_nearby_places(
        lon=lon,
        lat=lat,
        radius_m=radius_m,
        categories=cat_list,
        limit=limit,
        at_time=parsed_dt,
    )


@router.get("/emergency/resources")
def get_emergency_resources(
    lon: float = Query(..., ge=-180.0, le=180.0, description="WGS84 longitude"),
    lat: float = Query(..., ge=-90.0, le=90.0, description="WGS84 latitude"),
    radius_m: float = Query(default=3000.0, gt=0.0, le=20000.0),
    limit_per_category: int = Query(default=5, ge=1, le=25),
    at_time: Optional[str] = Query(default=None, description="ISO 8601 evaluation timestamp"),
    svc: EmergencyResourceService = Depends(get_resource_service),
) -> Dict[str, Any]:
    parsed_dt = _parse_optional_iso(at_time)
    return svc.lookup_emergency_resources(
        lon=lon,
        lat=lat,
        radius_m=radius_m,
        limit_per_category=limit_per_category,
        at_time=parsed_dt,
    )


@router.post("/sos/preview")
def post_sos_preview(
    payload: SOSPreviewRequest,
    sos: SOSService = Depends(get_sos_service),
) -> Dict[str, Any]:
    try:
        return sos.create_preview(
            coordinates=payload.coordinates,
            recipients=[r.model_dump() for r in payload.recipients],
            mode=payload.mode,
            note=payload.note,
            trigger_source=payload.trigger_source,
            auto_triggered=payload.auto_triggered,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/sos/test")
def post_sos_test(
    payload: SOSConfirmRequest,
    sos: SOSService = Depends(get_sos_service),
) -> Dict[str, Any]:
    try:
        return sos.confirm_sos(
            preview_id=payload.preview_id,
            user_confirmed=payload.user_confirmed,
            acknowledged_preview=payload.acknowledged_preview,
            expected_mode="test",
            trigger_source=payload.trigger_source,
            auto_triggered=payload.auto_triggered,
            simulate_failure=payload.simulate_failure,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/sos/share")
def post_sos_share(
    payload: SOSConfirmRequest,
    sos: SOSService = Depends(get_sos_service),
) -> Dict[str, Any]:
    try:
        return sos.confirm_sos(
            preview_id=payload.preview_id,
            user_confirmed=payload.user_confirmed,
            acknowledged_preview=payload.acknowledged_preview,
            expected_mode="share",
            trigger_source=payload.trigger_source,
            auto_triggered=payload.auto_triggered,
            simulate_failure=payload.simulate_failure,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/sos/cancel")
def post_sos_cancel(
    payload: SOSCancelRequest,
    sos: SOSService = Depends(get_sos_service),
) -> Dict[str, Any]:
    try:
        return sos.cancel_sos(preview_id=payload.preview_id, reason=payload.reason)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
