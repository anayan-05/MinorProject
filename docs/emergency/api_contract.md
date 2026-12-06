# PathPilot Emergency Resources & SOS — API Contract

**Schema Version:** `1.0.0`  
**Owner:** Ayushman (`feature/navigation-sos`)  
**Consumers:** Deep (Android App Integration), Debajyoti (Audio Advisory Integration)  
**Base Path:** `/api/v1`

---

## 1. Critical Safety & Truthfulness Invariants
1. **Verified Sources Only:** Facilities come from Amisa's clipped OSM extract (`data/geospatial/osm/kolkata_district_pois.geojson`) and official helplines come from verified portals (`https://kolkatapolice.gov.in/`, `https://www.india.gov.in`, `https://wcd.gov.in`) recorded in `emergency/data/kolkata_official_helplines.json`.
2. **No Invented Contacts or Status:** Unmapped OSM phone numbers remain `null`; missing/unparseable `opening_hours` remain `"unknown"`.
3. **Preview -> Explicit Confirmation -> Send/Test:** No SOS endpoint sends an alert without first creating a preview (`POST /api/v1/sos/preview`) and receiving explicit confirmation (`user_confirmed=true`, `acknowledged_preview=true`).
4. **Audio Never Auto-Triggers SOS:** Any SOS preview or confirmation with `auto_triggered=true` or `trigger_source` in `{"audio_auto", "auto_audio", "acoustic_auto", "background_audio"}` is rejected (`HTTP 422`).
5. **Honest Test vs Live Distinction:** Demo/test executions return `is_test: true, status: "test_sent"`. Live shares without a configured dispatch gateway honestly return `status: "failed"` with direct-dial fallback helplines (`112`, `1091`, `100`).

---

## 2. `GET /api/v1/emergency/resources`
Query params: `lon`, `lat`, `radius_m` (default `3000`), `limit_per_category` (default `5`), `at_time` (optional ISO 8601).

Returns `official_helplines`, `nearby_facilities` (`police`, `hospital`, `clinic`, `pharmacy` sorted by metric distance in `EPSG:32645`), `source_attribution`, and `warnings`.

---

## 3. SOS Workflow Endpoints

### `POST /api/v1/sos/preview`
Creates an ephemeral SOS preview (`status: "pending_confirmation"`) with `preview_id`, `expires_at`, exact `[lon, lat]`, `recipients`, `message_preview`, `nearest_verified_police`, and `official_helplines`.

### `POST /api/v1/sos/test`
Executes a simulated demo SOS (`is_test: true`, `status: "test_sent"` or `"failed"` if `simulate_failure=true`) after validating `user_confirmed=true` and `acknowledged_preview=true`.

### `POST /api/v1/sos/share`
Attempts live SOS dispatch via the configured provider after validating `user_confirmed=true` and `acknowledged_preview=true`. Returns `status: "sent"` only if the provider confirms delivery; otherwise returns `status: "failed"` with direct-dial fallback numbers.

### `POST /api/v1/sos/cancel`
Cancels an active `preview_id` (`status: "cancelled"`), preventing any subsequent dispatch.
