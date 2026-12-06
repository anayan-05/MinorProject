# PathPilot Mobile API Integration Guide (`/api/v1`)
**Version:** `1.0.0`  
**Owner:** Deep Pathak (`mobile/`)  
**Aligned Contracts:** `docs/nlp/api_contract.md`, `docs/audio/api_contract.json`, `geospatial/contracts/schemas/mobile_location.schema.json`

---

## 1. Shared Conventions
- **Coordinates:** WGS84 GeoJSON `[longitude, latitude]`.
- **Units:** Distance in **metres**, duration in **seconds**, timestamps in **ISO 8601 with timezone**.
- **Flags:** Every response carries `schema_version`, `generated_at`, `is_mock`, and `warnings`.
- **Unknowns:** Explicitly `null` or `"unknown"` — never silently `0` or `"reported_closed"`.

---

## 2. Endpoints Consumed by Mobile Client (`mobile/src/services/apiClient.ts`)
| Endpoint | Method | Producer | Key Fields Verified |
|---|---|---|---|
| `/api/v1/health` | `GET` | Backend | `status`, `service`, `version`, `is_mock` |
| `/api/v1/routes/alternatives` | `POST` | Ayushman / Amisa | Up to 3 distinct routes (`safest`, `balanced`, `fastest`), `score_components`, `evidence_coverage`, `uncertainty_level`, `amenity_summary`, `source_timestamps`, `geometry` |
| `/api/v1/places/nearby` | `GET` | Amisa / Ayushman | `places[]` with `osm_id`, `opening_status` (`reported_open \| reported_closed \| unknown`), `contact_phone` |
| `/api/v1/reviews/analyse` | `POST` | Anayan | `results[]` with `aspect`, `sentiment`, `confidence`, `evidence_text`, `source_date`, `anonymised`, `limitations` |
| `/api/v1/audio/analyse` | `POST` | Debajyoti | `multipart/form-data`, `detected_cues[]`, `requires_user_confirmation: true`, `limitations` |
| `/api/v1/sos/test` | `POST` | Ayushman | `status: "test_confirmed"`, `recipients_notified`, `timestamp` |
| `/api/v1/sos/share` | `POST` | Ayushman | `status: "sent" \| "failed" \| "cancelled"` |
