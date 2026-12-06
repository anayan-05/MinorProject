"""End-to-end integration tests for the unified PathPilot FastAPI backend."""

from __future__ import annotations

import base64
import io
import wave
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.app import create_unified_app
from emergency.resources import EmergencyResourceService
from emergency.sos import SOSService
from navigation.graph_loader import load_kolkata_network

_APP = None


def _get_client() -> TestClient:
    global _APP
    if _APP is None:
        bundle = load_kolkata_network()
        res_svc = EmergencyResourceService(pois=bundle.pois)
        sos_svc = SOSService(resource_service=res_svc)
        _APP = create_unified_app(bundle=bundle, resource_service=res_svc, sos_service=sos_svc)
    return TestClient(_APP)


def _make_wav_base64(duration_s: float = 1.0, sample_rate: int = 16000) -> str:
    n_samples = int(duration_s * sample_rate)
    t = np.linspace(0.0, duration_s, n_samples, endpoint=False)
    pcm = (0.1 * np.sin(2.0 * np.pi * 440.0 * t) * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_unified_health_reports_all_subsystems() -> None:
    client = _get_client()
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["is_mock"] is False
    assert data["subsystems"]["navigation"]["nodes"] > 40000
    assert data["subsystems"]["navigation"]["pois"] == 1414
    assert "nlp" in data["subsystems"]
    assert "audio" in data["subsystems"]
    has_geo = Path("data/processed/geospatial/road_segment_safety_scores.geojson").is_file()
    assert data["subsystems"]["geospatial_scores_preloaded"] is has_geo


def test_unified_routes_and_nearby_places_kolkata() -> None:
    client = _get_client()
    route_resp = client.post(
        "/api/v1/routes/alternatives",
        json={
            "origin": [88.3516, 22.5535],
            "destination": [88.3639, 22.5320],
            "departure_time": "2026-12-06T20:30:00+05:30",
        },
    )
    assert route_resp.status_code == 200
    rdata = route_resp.json()
    assert rdata["status"] == "ok"
    assert 1 <= len(rdata["routes"]) <= 3
    assert rdata["is_mock"] is False

    places_resp = client.get("/api/v1/places/nearby?lon=88.3516&lat=22.5535&radius_m=1500")
    assert places_resp.status_code == 200
    pdata = places_resp.json()
    assert pdata["count"] > 0
    assert pdata["is_mock"] is False


def test_unified_reviews_analyse_endpoint() -> None:
    client = _get_client()
    resp = client.post(
        "/api/v1/reviews/analyse",
        json={
            "schema_version": "1.0.0",
            "location_id": "kmc_ward_063_park_street",
            "coordinates": [88.3516, 22.5535],
            "reviews": [
                {
                    "review_id": "r_int_1",
                    "text": "Bright street lighting and open pharmacies near the metro exit.",
                    "source_id": "integration_test",
                    "source_date": "2026-12-06T19:00:00+05:30",
                    "candidate_aspects": ["lighting", "commercial_activity"],
                }
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["results"]) == 2
    has_weights = (Path("artifacts/models/pathpilot-roberta-absa") / "config.json").is_file()
    assert data["is_mock"] is (not has_weights)
    for item in data["results"]:
        assert item["sentiment"] in {"positive", "negative", "neutral"}
        assert "safety_score" not in item


def test_unified_audio_analyse_formdata_requires_confirmation() -> None:
    client = _get_client()
    wav_b64 = _make_wav_base64()
    resp = client.post(
        "/api/v1/audio/analyse",
        data={
            "audio_base64": wav_b64,
            "confidence_threshold": "0.60",
            "is_mock": "false",
            "device_timestamp": "2026-12-06T19:00:00+05:30",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["requires_user_confirmation"] is True


def test_unified_two_step_sos_flow_and_auto_trigger_block() -> None:
    client = _get_client()
    preview_resp = client.post(
        "/api/v1/sos/preview",
        json={
            "coordinates": [88.3516, 22.5535],
            "recipients": [{"name": "Guardian", "channel": "sms", "contact": "+91 98300 12345"}],
            "mode": "test",
            "note": "[TEST DEMO] Integration check",
            "trigger_source": "user_manual",
            "auto_triggered": False,
        },
    )
    assert preview_resp.status_code == 200
    preview_id = preview_resp.json()["preview_id"]

    confirm_resp = client.post(
        "/api/v1/sos/test",
        json={
            "preview_id": preview_id,
            "user_confirmed": True,
            "acknowledged_preview": True,
            "trigger_source": "user_manual",
            "auto_triggered": False,
        },
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["status"] == "test_sent"

    auto_block = client.post(
        "/api/v1/sos/preview",
        json={
            "coordinates": [88.3516, 22.5535],
            "recipients": [{"name": "Guardian", "channel": "sms", "contact": "+91 98300 12345"}],
            "mode": "test",
            "trigger_source": "audio",
            "auto_triggered": True,
        },
    )
    assert auto_block.status_code == 422
