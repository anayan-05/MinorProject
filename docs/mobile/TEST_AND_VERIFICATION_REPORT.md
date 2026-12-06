# PathPilot Mobile Test & Verification Report
**Owner:** Deep Pathak (`feature/mobile-ui`)  
**Date:** 6 December 2026

---

## 1. Automated Verification Suites
1. **Cross-Team Contract & Manifest Verifier (`tests/mobile/run_contract_tests.py`):**
   - Validates `is_mock: true` flags across all fixtures.
   - Validates 37 Kolkata `[longitude, latitude]` coordinate pairs with zero inverted `[lat, lon]` coordinates.
   - Validates alignment with Anayan's 8 canonical NLP aspects (`ml/nlp/labels.py`).
   - Validates alignment with Amisa's 6 scoring components and `mobile_location.schema.json` interpretation enum.
   - Validates Debajyoti's `requires_user_confirmation: true` audio constraint and Android foreground microphone manifest permissions.
2. **TypeScript Compiler (`npx.cmd tsc --noEmit`):** Verifies strict type safety across all screens, components, services, and contracts.
3. **Jest Unit Test Suite (`npm.cmd test`):**
   - `mobile/__tests__/api_contract.test.ts`
   - `mobile/__tests__/mock_fixtures.test.ts`
   - `mobile/__tests__/safety_logic.test.ts` (covers permission denial, GPS off, manual origin fallback, no route, 503 API failure, offline degradation, stale data warning, mic consent/denial, and SOS test mode).

---

## 2. QA Edge-Case Coverage Matrix
| Edge Case | Implemented Behaviour |
|---|---|
| **Location Permission Denied** | `locationService` catches denial and switches cleanly to manual Kolkata landmark / coordinate origin. |
| **GPS Provider Off** | `PathPilotLocationModule.isGpsEnabled()` detects disabled providers and shows Manual Fallback state. |
| **No Network / Offline** | `apiClient` catches network failure and serves cached Kolkata mock fixtures with visible `OFFLINE FALLBACK` banner (`is_mock: true`). |
| **API Failure (503)** | `apiClient` surfaces explicit error state or safe fallback without crashing UI; SOS explicitly reports `failed` (never claims sent). |
| **No Route Found** | `RouteAlternativesScreen` renders `"No Distinct Routes Found"` empty state with retry action. |
| **Stale Geospatial Data** | `MockBanner` and `WarningAlert` display `"STALE DATA WARNING"` when timestamps exceed 14 days. |
| **Audio Denial / False Positive** | Start button disabled until explicit consent; mic denial throws handled error; cues trigger `AudioAdvisoryModal` requiring user confirmation; never auto-SOS. |
| **SOS Cancel** | 5-second countdown with `CANCEL SOS` button immediately aborts dispatch and records `status: "cancelled"`. |
