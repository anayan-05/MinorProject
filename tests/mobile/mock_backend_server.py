#!/usr/bin/env python3
"""
PathPilot Local USB-Debug Integration Server (Dev/Mock Bridge)
Serves /api/v1/* over HTTP on port 8000 for testing the physical Android phone
via `adb reverse tcp:8000 tcp:8000` before Ayushman merges navigation/ & emergency/.

Every response transparently marks `"is_mock": true` when using fixture/synthetic payloads.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
NLP_MOCK_PATH = REPO_ROOT / "docs" / "nlp" / "mock_reviews_analyse_response.json"
AUDIO_MOCK_PATH = REPO_ROOT / "ml" / "audio" / "fixtures" / "mock_audio_analysis_response.json"
POIS_PATH = REPO_ROOT / "data" / "geospatial" / "osm" / "kolkata_district_pois.geojson"


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


def _load_json(path: Path, fallback: dict[str, Any]) -> dict[str, Any]:
    if path.is_file():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return fallback


class PathPilotDevHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path.startswith("/api/v1/health"):
            self._send_json(
                200,
                {
                    "schema_version": "1.0.0",
                    "generated_at": _now_iso(),
                    "is_mock": True,
                    "status": "ok",
                    "service": "PathPilot USB Debug Integration Server",
                    "version": "1.0.0",
                    "timestamp": _now_iso(),
                    "warnings": [
                        "Dev integration bridge active (is_mock=true); awaiting routing service merge."
                    ],
                },
            )
            return

        if self.path.startswith("/api/v1/places/nearby"):
            places = []
            if POIS_PATH.is_file():
                with open(POIS_PATH, "r", encoding="utf-8") as f:
                    geo = json.load(f)
                for feat in geo.get("features", []):
                    props = feat.get("properties", {})
                    cat = props.get("poi_category") or props.get("amenity")
                    name = props.get("name")
                    if not name or cat not in ("police", "hospital", "pharmacy"):
                        continue
                    geom = feat.get("geometry", {})
                    coords = (
                        geom["coordinates"]
                        if geom.get("type") == "Point"
                        else geom["coordinates"][0][0]
                    )
                    oh = props.get("opening_hours")
                    places.append(
                        {
                            "id": f"place_osm_{props.get('id')}",
                            "osm_id": f"{props.get('osm_type', 'node')}/{props.get('id')}",
                            "name": name,
                            "category": cat,
                            "location": coords,
                            "distance_meters": 450,
                            "opening_hours_raw": oh,
                            "opening_status": "reported_open" if oh == "24/7" else "unknown",
                            "status_evaluated_at": _now_iso(),
                            "address": props.get("addr:street") or "Kolkata District (OSM)",
                            "contact_phone": props.get("phone"),
                            "source_dataset": "osm",
                            "source_date": "2026-11-18",
                        }
                    )
                    if len(places) >= 12:
                        break
            self._send_json(
                200,
                {
                    "schema_version": "1.0.0",
                    "generated_at": _now_iso(),
                    "is_mock": True,
                    "center": [88.3516, 22.5535],
                    "radius_meters": 1500,
                    "total_count": len(places),
                    "places": places,
                    "warnings": ["Served from real Kolkata OSM GeoJSON extract (is_mock=true for ETA evaluation)."],
                },
            )
            return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        _ = self.rfile.read(length) if length > 0 else b""

        if self.path.startswith("/api/v1/reviews/analyse"):
            payload = _load_json(NLP_MOCK_PATH, {"is_mock": True, "results": []})
            payload["generated_at"] = _now_iso()
            payload["is_mock"] = True
            self._send_json(200, payload)
            return

        if self.path.startswith("/api/v1/audio/analyse"):
            payload = _load_json(
                AUDIO_MOCK_PATH,
                {"is_mock": True, "requires_user_confirmation": True, "detected_cues": []},
            )
            payload["generated_at"] = _now_iso()
            payload["is_mock"] = True
            payload["requires_user_confirmation"] = True
            self._send_json(200, payload)
            return

        if self.path.startswith("/api/v1/sos/test"):
            self._send_json(
                200,
                {
                    "schema_version": "1.0.0",
                    "generated_at": _now_iso(),
                    "is_mock": True,
                    "request_id": "sos_usb_bridge_test",
                    "status": "test_confirmed",
                    "timestamp": _now_iso(),
                    "recipients_notified": ["USB Test Gateway (Demo Only)"],
                    "message": "DEMO TEST SOS CONFIRMED via laptop USB bridge. No real dispatch.",
                },
            )
            return

        if self.path.startswith("/api/v1/routes/alternatives"):
            self._send_json(
                200,
                {
                    "schema_version": "1.0.0",
                    "generated_at": _now_iso(),
                    "is_mock": True,
                    "request_id": "req_usb_bridge_01",
                    "origin": [88.3516, 22.5535],
                    "destination": [88.4326, 22.5769],
                    "departure_time": _now_iso(),
                    "routes": [],
                    "warnings": [
                        "USB bridge active; routing engine pending Ayushman merge. Mobile client will render Kolkata fallback routes."
                    ],
                },
            )
            return

        self._send_json(404, {"error": "Endpoint not found"})


def main() -> None:
    server = HTTPServer(("127.0.0.1", 8000), PathPilotDevHandler)
    print("PathPilot USB Integration Bridge listening on http://127.0.0.1:8000")
    print("Run `adb reverse tcp:8000 tcp:8000` on your workstation to connect your phone.")
    server.serve_forever()


if __name__ == "__main__":
    main()
