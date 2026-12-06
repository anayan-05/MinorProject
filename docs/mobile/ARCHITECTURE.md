# PathPilot Mobile Architecture & Design Specification
**Owner:** Deep Pathak (Android App + Integration)  
**Branch:** `feature/mobile-ui`  
**Stack:** React Native 0.74.5 + TypeScript + Native Android Kotlin Modules (`PathPilotLocation`, `PathPilotAudio`)

---

## 1. Visual Design System & Reference Synthesis
The UI/UX fuses the supplied design references (`Screenshot 2026-12-06 ...png`) with safety-first accessibility (`>= 48dp` touch targets and `>= 4.5:1` WCAG AA contrast):
- **Brand Palette:** Deep Midnight Navy (`#0B2545`) primary CTAs and Trusted Contacts banner; Teal/Mint (`#0D9488` / `#CCFBF1`) for Recommended routes and active monitoring; Crimson (`#C62828`) SOS button with concentric soft halo rings; Gold (`#FBBF24`) active tab capsule & filter pills; Pastel metric tiles (`#E0F2FE`, `#DCFCE7`, `#FFEDD5`) for ETA, distance, and coverage.
- **Floating Capsule Bottom Bar:** Dark capsule (`#111827`) housing `Home`, `Routes`, `Safety`, and `Settings`.
- **Truthfulness UI Guardrails:**
  - `MockBanner` explicitly flags `is_mock: true`, offline fallback, or stale data (>14 days).
  - `SafetyScoreBadge` displays provisional score (`0-100`) and interpretation (`lower_concern`, `moderate_concern`, `higher_concern`, or `insufficient_evidence`).
  - `AmenityStatusChip` separates `reported_open`, `reported_closed`, and `unknown` OSM opening hours.

---

## 2. Native Android Architecture (`mobile/android/`)
1. **`PathPilotLocationModule.kt`**: Interfaces directly with Android `LocationManager` to check `GPS_PROVIDER` / `NETWORK_PROVIDER` state, handle permission denial, and supply WGS84 `[longitude, latitude]` fixes with manual Kolkata fallback when GPS is off.
2. **`PathPilotAudioModule.kt`**: Enforces Debajyoti's `docs/audio/privacy_and_android_constraints.md`:
   - User-started 16 kHz, 16-bit mono PCM capture strictly into a volatile RAM buffer (0 bytes written to disk).
   - Persistent low-priority notification (`PathPilot Audio Guardian Active`) with a `[Stop Monitoring]` broadcast action button.
   - Zeroes sensitive RAM arrays immediately after Base64 WAV handoff.
3. **`MapViewSpike.tsx`**: Wraps `@maplibre/maplibre-react-native` (requires native Android build; not supported in Expo Go) alongside an interactive Kolkata WGS84 SVG vector canvas so route geometry, nearby OSM POIs, and layer toggles work seamlessly both online and offline.

---

## 3. Cross-Team Integration Boundaries
- **NLP (`docs/nlp/api_contract.md`, Anayan):** `ReviewInsightsScreen` consumes `results`, `model_domain`, `anonymised`, `source_date`, `limitations`, and all 8 canonical aspects from `ml/nlp/labels.py`.
- **Audio (`docs/audio/api_contract.json`, Debajyoti):** `AudioConsentCaptureScreen` & `AudioAdvisoryModal` consume `detected_cues`, enforce `requires_user_confirmation: true`, and present `[I am Safe]`, `[View Emergency Res.]`, and `[Open SOS Confirmation Screen]`.
- **Geospatial (`geospatial/contracts/schemas/`, Amisa):** `RouteDetailEvidenceScreen` presents Amisa's 6 components (`osm_lighting`, `viirs_ambient_radiance`, `road_condition`, `poi_presence`, `poi_hours_activity`, `network_connectivity`), `evidence_coverage`, `uncertainty_level`, and `source_timestamps`.
- **Routing & SOS (Ayushman):** Client adheres to `/api/v1/routes/alternatives`, `/api/v1/places/nearby`, `/api/v1/sos/test`, and `/api/v1/sos/share`; `tests/mobile/mock_backend_server.py` bridges local USB testing until `navigation/` and `emergency/` merge.
