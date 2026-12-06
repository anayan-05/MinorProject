"""Unified PathPilot FastAPI backend for laptop + USB Android testing.

Mounts all subsystem routes under /api/v1:
- Navigation & Route Alternatives (Ayushman): /api/v1/routes/alternatives
- Emergency Resources & Confirmed SOS (Ayushman): /api/v1/places/nearby, /api/v1/emergency/resources, /api/v1/sos/*
- Review ABSA NLP (Anayan): /api/v1/reviews/analyse, /api/v1/reviews/health
- Audio Cue Analysis (Debajyoti): /api/v1/audio/analyse (strictly requires_user_confirmation=True)
- Unified Health Probe: /api/v1/health

Run locally:
    uvicorn backend.app:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import base64
import datetime as dt
import io
import json
import os
import wave
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from emergency import api as emergency_api
from emergency.resources import EmergencyResourceService
from emergency.sos import SOSService
from ml.audio.src.inference import AudioInferenceEngine
from ml.nlp.api import get_review_engine, router as nlp_router
from navigation.api import NavigationContainer, get_network_bundle, nav_router
from navigation.config import ENGINE_VERSION, SCHEMA_VERSION
from navigation.graph_loader import RoadNetworkBundle
from navigation.router import plan_routes
from navigation.api import RouteAlternativesRequest, ProfileWeightsInput

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUDIO_WEIGHTS = REPO_ROOT / "artifacts" / "models" / "pathpilot_audio_cnn_v1.pt"
DEFAULT_GEOSPATIAL_SCORES = (
    REPO_ROOT / "data" / "processed" / "geospatial" / "road_segment_safety_scores.geojson"
)


@lru_cache(maxsize=1)
def get_audio_engine() -> AudioInferenceEngine:
    """Load Debajyoti's audio model if weights exist; otherwise explicit mock mode."""
    has_weights = DEFAULT_AUDIO_WEIGHTS.is_file()
    return AudioInferenceEngine(
        weights_path=str(DEFAULT_AUDIO_WEIGHTS) if has_weights else None,
        is_mock=not has_weights,
    )


@lru_cache(maxsize=1)
def load_geospatial_external_evidence() -> Optional[Dict[Any, Dict[str, Any]]]:
    """Optional startup loader for Amisa's processed road_segment_safety_scores.geojson."""
    if not DEFAULT_GEOSPATIAL_SCORES.is_file():
        return None
    try:
        doc = json.loads(DEFAULT_GEOSPATIAL_SCORES.read_text(encoding="utf-8"))
        scores_by_osm: Dict[int, list[float]] = {}
        for feat in doc.get("features", []):
            props = feat.get("properties") or {}
            score = props.get("score")
            if score is None:
                continue
            osm_id = props.get("osm_id")
            if osm_id is None:
                seg_id = str(props.get("segment_id") or "")
                parts = seg_id.split(":")
                if len(parts) >= 2 and parts[1].isdigit():
                    osm_id = int(parts[1])
            if osm_id is None:
                continue
            scores_by_osm.setdefault(int(osm_id), []).append(float(score))

        mapping: Dict[Any, Dict[str, Any]] = {}
        for osm_id, vals in scores_by_osm.items():
            avg_score = sum(vals) / len(vals)
            # Convert 0-100 safety score (higher = safer) into bounded risk adjustment
            risk_delta = round((50.0 - avg_score) / 500.0, 4)
            mapping[osm_id] = {
                "risk_delta": max(-0.15, min(0.15, risk_delta)),
                "geospatial_score": round(avg_score, 2),
            }
        return mapping or None
    except Exception:
        return None


def _decode_wav_bytes_to_float_array(raw_bytes: bytes) -> tuple[np.ndarray, int]:
    """Decode ephemeral WAV bytes in RAM (never written to disk)."""
    with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
        sample_rate = wf.getframerate()
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())

    if sampwidth == 2:
        arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 1:
        arr = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

    if n_channels > 1:
        arr = arr.reshape(-1, n_channels).mean(axis=1)
    return arr, sample_rate


def create_unified_app(
    bundle: Optional[RoadNetworkBundle] = None,
    resource_service: Optional[EmergencyResourceService] = None,
    sos_service: Optional[SOSService] = None,
) -> FastAPI:
    """Build unified FastAPI server exposing all PathPilot /api/v1 endpoints."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if bundle is None:
            # Warm graph, geospatial scores, NLP ABSA, and audio CNN on server boot
            # so the first mobile request does not hit cold-start latency.
            get_network_bundle()
            load_geospatial_external_evidence()
            get_review_engine()
            get_audio_engine()
        yield

    app = FastAPI(
        title="PathPilot Unified Backend API",
        version=SCHEMA_VERSION,
        description=(
            "Unified local FastAPI backend combining Routing, Verified Emergency/SOS, "
            "Geospatial Safety Evidence, Review ABSA NLP, and User-Confirmed Audio Cue Analysis."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    container = NavigationContainer(bundle=bundle)
    res_svc = resource_service or (
        EmergencyResourceService(pois=bundle.pois) if bundle is not None else None
    )
    sos_svc = sos_service or (SOSService(resource_service=res_svc) if res_svc is not None else None)

    if bundle is not None:
        app.dependency_overrides[get_network_bundle] = container.get_bundle
    if res_svc is not None:
        app.dependency_overrides[emergency_api.get_resource_service] = lambda: res_svc
    if sos_svc is not None:
        app.dependency_overrides[emergency_api.get_sos_service] = lambda: sos_svc

    @app.get("/api/v1/health")
    def unified_health(
        net_bundle: RoadNetworkBundle = Depends(get_network_bundle),
    ) -> Dict[str, Any]:
        nlp_engine = get_review_engine()
        audio_engine = get_audio_engine()
        geo_scores = load_geospatial_external_evidence()
        return {
            "status": "ok",
            "service": "PathPilot Unified Backend (Navigation + Emergency + NLP + Audio)",
            "version": SCHEMA_VERSION,
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
            "is_mock": False,
            "subsystems": {
                "navigation": {
                    "nodes": net_bundle.graph.number_of_nodes(),
                    "edges": net_bundle.graph.number_of_edges(),
                    "pois": len(net_bundle.pois),
                },
                "nlp": {
                    "model_loaded": nlp_engine.is_loaded,
                    "model_version": nlp_engine.model_version,
                    "is_mock": not nlp_engine.is_loaded,
                },
                "audio": {
                    "weights_loaded": not audio_engine.is_mock,
                    "model_version": audio_engine.model_version,
                    "is_mock": audio_engine.is_mock,
                },
                "geospatial_scores_preloaded": geo_scores is not None,
            },
            "warnings": [
                "Route scores and durations are static estimates; no live traffic or live shop occupancy is claimed."
            ],
        }

    @app.post("/api/v1/routes/alternatives")
    def unified_routes_alternatives(
        payload: RouteAlternativesRequest,
        net_bundle: RoadNetworkBundle = Depends(get_network_bundle),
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

        from navigation.config import ProfileWeights, RoutingConfig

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

        ext_map: Optional[Dict[Any, Dict[str, Any]]] = load_geospatial_external_evidence()
        if payload.external_segment_evidence:
            merged = dict(ext_map or {})
            for k, v in payload.external_segment_evidence.items():
                merged[int(k) if k.isdigit() else k] = v
            ext_map = merged

        try:
            return plan_routes(
                bundle=net_bundle,
                origin=payload.origin,
                destination=payload.destination,
                departure_time=dep_dt,
                config=cfg,
                custom_weights=custom_weights,
                external_evidence_by_osm_id=ext_map,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/audio/analyse")
    async def post_audio_analyse(
        audio_base64: Optional[str] = Form(default=None),
        file: Optional[UploadFile] = File(default=None),
        confidence_threshold: float = Form(default=0.60),
        is_mock: Optional[str] = Form(default=None),
        device_timestamp: Optional[str] = Form(default=None),
    ) -> Dict[str, Any]:
        _ = device_timestamp  # accepted per mobile FormData contract
        engine = get_audio_engine()

        if (is_mock and is_mock.lower() == "true") or (audio_base64 is None and file is None):
            mock_engine = AudioInferenceEngine(is_mock=True)
            res = mock_engine.analyse(np.zeros(16000, dtype=np.float32), sample_rate=16000)
            res["requires_user_confirmation"] = True
            return res

        raw_bytes: Optional[bytes] = None
        if file is not None:
            raw_bytes = await file.read()
        elif audio_base64:
            try:
                raw_bytes = base64.b64decode(audio_base64)
            except Exception as exc:
                raise HTTPException(status_code=422, detail=f"Invalid audio_base64: {exc}") from exc

        try:
            waveform, sr = _decode_wav_bytes_to_float_array(raw_bytes or b"")
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Invalid WAV audio payload: {exc}") from exc

        res = engine.analyse(
            audio_input=waveform,
            sample_rate=sr,
            override_threshold=float(confidence_threshold),
        )
        res["requires_user_confirmation"] = True
        return res

    # Include remaining navigation/emergency/NLP routes (health and routes/alternatives are
    # registered above so they win precedence over nav_router's standalone versions)
    app.include_router(nav_router)
    app.include_router(emergency_api.router)
    app.include_router(nlp_router)
    return app


app = create_unified_app()
