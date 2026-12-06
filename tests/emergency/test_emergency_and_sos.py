"""Tests for verified emergency resources lookup and user-confirmed SOS service."""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from emergency.resources import EmergencyResourceService
from emergency.sos import SOSService
from navigation.api import create_app
from navigation.graph_loader import PoiRecord, build_graph_from_road_features

IST = ZoneInfo("Asia/Kolkata")


def _sample_emergency_pois() -> list[PoiRecord]:
    return [
        PoiRecord(
            poi_id="node:1",
            osm_id=1,
            osm_type="node",
            poi_category="police",
            name="Park Street PS",
            lon=88.352,
            lat=22.554,
            opening_hours="24/7",
            phone="+913322268321",
            operator="Kolkata Police",
            addr_street="Park Street",
            addr_postcode="700016",
            website=None,
            timestamp=1760000000,
        ),
        PoiRecord(
            poi_id="node:2",
            osm_id=2,
            osm_type="node",
            poi_category="hospital",
            name="Unnamed Clinic Without Phone",
            lon=88.353,
            lat=22.555,
            opening_hours=None,  # must stay unknown
            phone=None,  # must stay null (never invented!)
            operator=None,
            addr_street=None,
            addr_postcode=None,
            website=None,
            timestamp=1760000000,
        ),
    ]


def test_emergency_lookup_preserves_null_phone_and_unknown_hours() -> None:
    svc = EmergencyResourceService(pois=_sample_emergency_pois())
    res = svc.lookup_emergency_resources(
        lon=88.3516,
        lat=22.5535,
        radius_m=2000.0,
        at_time=dt.datetime(2026, 12, 6, 21, 0, tzinfo=IST),
    )

    helpline_nums = {h["phone"] for h in res["official_helplines"]}
    assert {"112", "1091", "181", "100"}.issubset(helpline_nums)

    facilities = {f["resource_id"]: f for f in res["nearby_facilities"]}
    assert facilities["node:1"]["phone"] == "+913322268321"
    assert facilities["node:1"]["opening_status"] == "reported_open"
    assert facilities["node:2"]["phone"] is None
    assert facilities["node:2"]["opening_status"] == "unknown"


def test_sos_preview_confirm_test_cancel_and_failure_via_api() -> None:
    pois = _sample_emergency_pois()
    bundle = build_graph_from_road_features(
        [{"type": "Feature", "properties": {"id": 1, "highway": "residential"}, "geometry": {"type": "LineString", "coordinates": [[88.350, 22.550], [88.355, 22.555]]}}],
        pois=pois,
    )
    res_svc = EmergencyResourceService(pois=pois)
    sos_svc = SOSService(resource_service=res_svc)
    app = create_app(bundle=bundle, resource_service=res_svc, sos_service=sos_svc)
    client = TestClient(app)

    # 1. Verified emergency endpoint
    er = client.get("/api/v1/emergency/resources", params={"lon": 88.3516, "lat": 22.5535})
    assert er.status_code == 200
    assert len(er.json()["official_helplines"]) >= 5

    # 2. Preview -> test confirm
    prev = client.post(
        "/api/v1/sos/preview",
        json={
            "coordinates": [88.3516, 22.5535],
            "recipients": [{"name": "Mom", "channel": "sms", "contact": "+919000000000"}],
            "mode": "test",
            "note": "Walking home from metro",
        },
    )
    assert prev.status_code == 200
    p_data = prev.json()
    assert p_data["status"] == "pending_confirmation"
    assert p_data["is_test"] is True
    assert p_data["requires_explicit_confirmation"] is True

    # Missing confirmation -> 403
    unconfirmed = client.post(
        "/api/v1/sos/test",
        json={"preview_id": p_data["preview_id"], "user_confirmed": False},
    )
    assert unconfirmed.status_code == 403

    # Confirmed test -> test_sent
    confirmed = client.post(
        "/api/v1/sos/test",
        json={"preview_id": p_data["preview_id"], "user_confirmed": True, "acknowledged_preview": True},
    )
    assert confirmed.status_code == 200
    c_data = confirmed.json()
    assert c_data["status"] == "test_sent"
    assert c_data["is_test"] is True

    # 3. Preview -> cancel -> confirm cannot send
    prev2 = client.post(
        "/api/v1/sos/preview",
        json={
            "coordinates": [88.3516, 22.5535],
            "recipients": [{"name": "Friend", "channel": "sms", "contact": "+919000000001"}],
            "mode": "share",
        },
    ).json()
    cancelled = client.post(
        "/api/v1/sos/cancel",
        json={"preview_id": prev2["preview_id"], "reason": "false_alarm"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    after_cancel = client.post(
        "/api/v1/sos/share",
        json={"preview_id": prev2["preview_id"], "user_confirmed": True, "acknowledged_preview": True},
    )
    assert after_cancel.status_code == 200
    assert after_cancel.json()["status"] == "cancelled"

    # 4. Live share without configured SMS provider honestly reports failed + fallback helplines
    prev3 = client.post(
        "/api/v1/sos/preview",
        json={
            "coordinates": [88.3516, 22.5535],
            "recipients": [{"name": "Friend", "channel": "sms", "contact": "+919000000001"}],
            "mode": "share",
        },
    ).json()
    live_fail = client.post(
        "/api/v1/sos/share",
        json={"preview_id": prev3["preview_id"], "user_confirmed": True, "acknowledged_preview": True},
    )
    assert live_fail.status_code == 200
    assert live_fail.json()["status"] == "failed"
    assert live_fail.json()["is_test"] is False
    assert "112" in live_fail.json()["fallback_helplines"]

    # 5. Audio NEVER auto-triggers SOS
    audio_auto_prev = client.post(
        "/api/v1/sos/preview",
        json={
            "coordinates": [88.3516, 22.5535],
            "recipients": [{"name": "Friend", "channel": "sms", "contact": "+919000000001"}],
            "mode": "share",
            "trigger_source": "audio_auto",
            "auto_triggered": True,
        },
    )
    assert audio_auto_prev.status_code == 422


def test_sos_live_share_succeeds_with_configured_provider() -> None:
    res_svc = EmergencyResourceService(pois=_sample_emergency_pois())
    sos = SOSService(
        resource_service=res_svc,
        live_dispatch_provider=lambda rec: {"delivered": True, "receipt": {"msg_id": "tx_123"}},
    )
    prev = sos.create_preview(
        coordinates=[88.3516, 22.5535],
        recipients=[{"name": "Sister", "channel": "sms", "contact": "+919000000002"}],
        mode="share",
    )
    sent = sos.confirm_sos(preview_id=prev["preview_id"], user_confirmed=True)
    assert sent["status"] == "sent"
    assert sent["is_test"] is False
    assert sent["provider_receipt"]["msg_id"] == "tx_123"
