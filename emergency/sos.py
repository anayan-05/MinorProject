"""User-confirmed SOS preview, test, share, cancel, and failure state machine.

Critical Safety Invariants (PathPilot Handbook Sections 4, 9, 11, 15):
1. Preview before dispatch: SOS MUST first generate an explicit preview showing
   exact coordinates, recipients, message payload, and mode (test vs live).
2. Explicit user confirmation required: neither test nor live share may execute
   without `user_confirmed=True` and `acknowledged_preview=True`.
3. Audio NEVER auto-triggers SOS: any request originating from automatic audio
   detection (`auto_triggered=True` or `trigger_source` in forbidden audio values)
   is strictly rejected.
4. Honest status reporting: distinguishes `test_sent` (demo/test), `sent`
   (confirmed by configured real provider), `failed` (delivery failed or no live
   dispatch provider configured), and `cancelled`.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence
from zoneinfo import ZoneInfo

from emergency.resources import EmergencyResourceService
from navigation.config import KOLKATA_TIMEZONE, SCHEMA_VERSION

_IST = ZoneInfo(KOLKATA_TIMEZONE)

FORBIDDEN_AUTO_TRIGGER_SOURCES = frozenset(
    {"audio_auto", "auto_audio", "acoustic_auto", "background_audio"}
)


@dataclass
class SOSPreviewRecord:
    """Ephemeral in-memory SOS preview awaiting user confirmation or cancellation."""

    preview_id: str
    mode: str  # "test" | "share"
    is_test: bool
    coordinates: List[float]  # [lon, lat]
    recipients: List[Dict[str, Any]]
    message_text: str
    trigger_source: str
    nearby_helplines: List[Dict[str, Any]]
    nearby_police: List[Dict[str, Any]]
    created_at_utc: dt.datetime
    expires_at_utc: dt.datetime
    status: str = "pending_confirmation"  # pending_confirmation | test_sent | sent | failed | cancelled
    metadata: Dict[str, Any] = field(default_factory=dict)


DispatchProviderFn = Callable[[SOSPreviewRecord], Dict[str, Any]]


def _unconfigured_live_dispatch_provider(preview: SOSPreviewRecord) -> Dict[str, Any]:
    """Default honest live-share provider when no SMS/gateway credentials exist."""
    return {
        "delivered": False,
        "error_code": "live_dispatch_provider_not_configured",
        "error_message": (
            "No live SMS/messaging gateway is configured on this local PathPilot backend. "
            "Use device native SMS/dialer to contact your recipient or dial 112 / 1091 / 100 directly."
        ),
    }


class SOSService:
    """Stateful (in-memory) two-step SOS service with strict confirmation and auditability."""

    def __init__(
        self,
        resource_service: Optional[EmergencyResourceService] = None,
        live_dispatch_provider: Optional[DispatchProviderFn] = None,
        preview_ttl_seconds: int = 300,
    ) -> None:
        self.resource_service = resource_service or EmergencyResourceService()
        self.live_dispatch_provider = (
            live_dispatch_provider or _unconfigured_live_dispatch_provider
        )
        self.preview_ttl_seconds = preview_ttl_seconds
        self._previews: Dict[str, SOSPreviewRecord] = {}

    @staticmethod
    def _validate_trigger_not_auto_audio(
        trigger_source: str,
        auto_triggered: bool,
    ) -> None:
        normalized = str(trigger_source or "").strip().lower()
        if auto_triggered or normalized in FORBIDDEN_AUTO_TRIGGER_SOURCES:
            raise ValueError(
                "SAFETY VIOLATION: Audio cue detection cannot automatically trigger SOS. "
                "SOS must be explicitly initiated and confirmed by the user."
            )

    @staticmethod
    def _validate_coordinates(coordinates: Sequence[float]) -> List[float]:
        if len(coordinates) != 2:
            raise ValueError("Coordinates must be [longitude, latitude] in WGS84.")
        lon, lat = float(coordinates[0]), float(coordinates[1])
        if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
            raise ValueError(f"Invalid WGS84 coordinates: [{lon}, {lat}]")
        return [round(lon, 7), round(lat, 7)]

    @staticmethod
    def _validate_recipients(recipients: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not recipients:
            raise ValueError("At least one SOS recipient must be specified for preview.")
        cleaned: List[Dict[str, Any]] = []
        for idx, rec in enumerate(recipients):
            name = str(rec.get("name") or f"Contact {idx + 1}").strip()
            channel = str(rec.get("channel") or "sms").strip().lower()
            contact = rec.get("contact")
            if not contact or not str(contact).strip():
                raise ValueError(f"Recipient '{name}' is missing a contact target.")
            cleaned.append(
                {
                    "name": name,
                    "channel": channel,
                    "contact": str(contact).strip(),
                }
            )
        return cleaned

    def create_preview(
        self,
        coordinates: Sequence[float],
        recipients: Sequence[Dict[str, Any]],
        mode: str = "test",
        note: Optional[str] = None,
        trigger_source: str = "user_manual",
        auto_triggered: bool = False,
    ) -> Dict[str, Any]:
        """Step 1: Build an explicit SOS preview without dispatching anything."""
        self._validate_trigger_not_auto_audio(trigger_source, auto_triggered)
        coords = self._validate_coordinates(coordinates)
        cleaned_recipients = self._validate_recipients(recipients)
        norm_mode = str(mode).strip().lower()
        if norm_mode not in {"test", "share"}:
            raise ValueError("SOS mode must be either 'test' or 'share'.")

        is_test = norm_mode == "test"
        now_utc = dt.datetime.now(dt.timezone.utc)
        expires_utc = now_utc + dt.timedelta(seconds=self.preview_ttl_seconds)
        now_ist = now_utc.astimezone(_IST)

        prefix = "[TEST / DEMO — NO REAL EMERGENCY] " if is_test else ""
        maps_link = f"https://maps.google.com/?q={coords[1]},{coords[0]}"
        custom_note = f" Note: {note.strip()}" if note and note.strip() else ""
        message_text = (
            f"{prefix}PathPilot SOS check-in from coordinates [{coords[0]}, {coords[1]}] "
            f"(lat={coords[1]}, lon={coords[0]}) at {now_ist.isoformat()}. "
            f"Map: {maps_link}.{custom_note}"
        )

        nearby_police = self.resource_service.find_nearby_emergency_facilities(
            lon=coords[0],
            lat=coords[1],
            radius_m=5000.0,
            limit_per_category=2,
            categories=["police"],
            at_time=now_ist,
        )
        helplines = self.resource_service.get_official_helplines(
            categories=["emergency_unified", "women_helpline", "police_control"]
        )

        preview_id = f"sos_{uuid.uuid4().hex[:12]}"
        record = SOSPreviewRecord(
            preview_id=preview_id,
            mode=norm_mode,
            is_test=is_test,
            coordinates=coords,
            recipients=cleaned_recipients,
            message_text=message_text,
            trigger_source=str(trigger_source),
            nearby_helplines=helplines,
            nearby_police=nearby_police,
            created_at_utc=now_utc,
            expires_at_utc=expires_utc,
        )
        self._previews[preview_id] = record

        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": now_utc.isoformat(),
            "preview_id": preview_id,
            "status": "pending_confirmation",
            "mode": norm_mode,
            "is_test": is_test,
            "is_mock": is_test,
            "requires_explicit_confirmation": True,
            "expires_at": expires_utc.isoformat(),
            "location": {
                "coordinates": coords,
                "crs": "EPSG:4326",
            },
            "recipients": cleaned_recipients,
            "message_preview": message_text,
            "nearest_verified_police": nearby_police,
            "official_helplines": helplines,
            "warnings": [
                "Nothing has been sent yet. Explicit user confirmation is required before dispatch.",
                "TEST MODE: confirming this preview will only simulate SOS locally."
                if is_test
                else "LIVE SHARE MODE: confirming will attempt real delivery via configured provider.",
            ],
        }

    def confirm_sos(
        self,
        preview_id: str,
        user_confirmed: bool,
        acknowledged_preview: bool = True,
        expected_mode: Optional[str] = None,
        trigger_source: str = "user_manual",
        auto_triggered: bool = False,
        simulate_failure: bool = False,
    ) -> Dict[str, Any]:
        """Step 2: Execute test or live share ONLY after explicit user confirmation."""
        self._validate_trigger_not_auto_audio(trigger_source, auto_triggered)

        now_utc = dt.datetime.now(dt.timezone.utc)
        record = self._previews.get(preview_id)
        if record is None:
            raise KeyError(f"SOS preview_id '{preview_id}' not found.")

        if expected_mode and record.mode != expected_mode:
            raise ValueError(
                f"Preview '{preview_id}' was created for mode='{record.mode}', "
                f"cannot confirm under mode='{expected_mode}'."
            )

        if record.status == "cancelled":
            return {
                "schema_version": SCHEMA_VERSION,
                "generated_at": now_utc.isoformat(),
                "preview_id": preview_id,
                "status": "cancelled",
                "mode": record.mode,
                "is_test": record.is_test,
                "is_mock": record.is_test,
                "confirmed_by_user": False,
                "warnings": ["This SOS preview was already cancelled and cannot be sent."],
            }

        if now_utc > record.expires_at_utc:
            record.status = "failed"
            return {
                "schema_version": SCHEMA_VERSION,
                "generated_at": now_utc.isoformat(),
                "preview_id": preview_id,
                "status": "failed",
                "error_code": "preview_expired",
                "mode": record.mode,
                "is_test": record.is_test,
                "is_mock": record.is_test,
                "confirmed_by_user": False,
                "warnings": [
                    "SOS preview expired before confirmation. Generate a fresh preview to continue."
                ],
            }

        if not user_confirmed or not acknowledged_preview:
            raise PermissionError(
                "Explicit user confirmation (user_confirmed=true and acknowledged_preview=true) "
                "is mandatory before SOS dispatch."
            )

        if simulate_failure:
            record.status = "failed"
            return {
                "schema_version": SCHEMA_VERSION,
                "generated_at": now_utc.isoformat(),
                "preview_id": preview_id,
                "status": "failed",
                "error_code": "simulated_delivery_failure",
                "mode": record.mode,
                "is_test": record.is_test,
                "is_mock": record.is_test,
                "confirmed_by_user": True,
                "location": {"coordinates": record.coordinates, "crs": "EPSG:4326"},
                "recipients": record.recipients,
                "fallback_helplines": ["112", "1091", "100"],
                "warnings": [
                    "SOS dispatch failed; please dial 112, 1091, or 100 directly on your phone."
                ],
            }

        if record.is_test:
            record.status = "test_sent"
            return {
                "schema_version": SCHEMA_VERSION,
                "generated_at": now_utc.isoformat(),
                "preview_id": preview_id,
                "status": "test_sent",
                "mode": "test",
                "is_test": True,
                "is_mock": True,
                "confirmed_by_user": True,
                "dispatched_at": now_utc.isoformat(),
                "location": {"coordinates": record.coordinates, "crs": "EPSG:4326"},
                "recipients": record.recipients,
                "message_dispatched": record.message_text,
                "warnings": [
                    "TEST / DEMO MODE: Simulated SOS completed. No real SMS or emergency call was sent."
                ],
            }

        # Live share mode: delegate to real configured provider and never lie about failure
        try:
            provider_result = self.live_dispatch_provider(record)
        except Exception as exc:
            provider_result = {
                "delivered": False,
                "error_code": "dispatch_exception",
                "error_message": str(exc),
            }

        if provider_result.get("delivered"):
            record.status = "sent"
            return {
                "schema_version": SCHEMA_VERSION,
                "generated_at": now_utc.isoformat(),
                "preview_id": preview_id,
                "status": "sent",
                "mode": "share",
                "is_test": False,
                "is_mock": False,
                "confirmed_by_user": True,
                "dispatched_at": now_utc.isoformat(),
                "location": {"coordinates": record.coordinates, "crs": "EPSG:4326"},
                "recipients": record.recipients,
                "message_dispatched": record.message_text,
                "provider_receipt": provider_result.get("receipt"),
                "warnings": [],
            }

        record.status = "failed"
        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": now_utc.isoformat(),
            "preview_id": preview_id,
            "status": "failed",
            "mode": "share",
            "is_test": False,
            "is_mock": False,
            "confirmed_by_user": True,
            "error_code": provider_result.get("error_code", "delivery_failed"),
            "error_message": provider_result.get(
                "error_message", "SOS delivery could not be confirmed."
            ),
            "location": {"coordinates": record.coordinates, "crs": "EPSG:4326"},
            "recipients": record.recipients,
            "fallback_helplines": ["112", "1091", "100"],
            "warnings": [
                "Real SOS share could NOT be delivered. Dial 112 / 1091 / 100 or use device native SMS immediately."
            ],
        }

    def cancel_sos(
        self,
        preview_id: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Cancel a pending SOS preview so it can never be dispatched."""
        now_utc = dt.datetime.now(dt.timezone.utc)
        record = self._previews.get(preview_id)
        if record is None:
            raise KeyError(f"SOS preview_id '{preview_id}' not found.")

        if record.status in {"sent", "test_sent"}:
            return {
                "schema_version": SCHEMA_VERSION,
                "generated_at": now_utc.isoformat(),
                "preview_id": preview_id,
                "status": record.status,
                "cancelled": False,
                "warnings": [
                    f"SOS '{preview_id}' already completed with status='{record.status}' and cannot be retroactively cancelled."
                ],
            }

        record.status = "cancelled"
        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": now_utc.isoformat(),
            "preview_id": preview_id,
            "status": "cancelled",
            "cancelled": True,
            "mode": record.mode,
            "is_test": record.is_test,
            "is_mock": record.is_test,
            "reason": reason or "user_cancelled",
            "warnings": ["SOS cancelled by user; no message was sent."],
        }
