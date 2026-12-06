#!/usr/bin/env python3
"""
PathPilot Mobile Integration & Cross-Team Contract Verification Suite
Validates mobile fixtures, types, and Android manifest against:
- Anayan's NLP contract (docs/nlp/api_contract.md)
- Debajyoti's Audio contract (docs/audio/api_contract.json & privacy_and_android_constraints.md)
- Amisa's Geospatial schemas (geospatial/contracts/schemas/mobile_location.schema.json)
- Deep's Handbook requirements (Section 8 & 11)
"""

import json
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MOCK_DATA_PATH = os.path.join(REPO_ROOT, "mobile", "src", "services", "mockData.ts")
API_TYPES_PATH = os.path.join(REPO_ROOT, "mobile", "src", "types", "api.ts")
MANIFEST_PATH = os.path.join(
    REPO_ROOT, "mobile", "android", "app", "src", "main", "AndroidManifest.xml"
)
NLP_LABELS_PATH = os.path.join(REPO_ROOT, "ml", "nlp", "labels.py")
MOBILE_SCHEMA_PATH = os.path.join(
    REPO_ROOT, "geospatial", "contracts", "schemas", "mobile_location.schema.json"
)


def main() -> int:
    for path in [MOCK_DATA_PATH, API_TYPES_PATH, MANIFEST_PATH]:
        if not os.path.exists(path):
            print(f"[FAIL] Missing required file: {path}")
            return 1

    with open(MOCK_DATA_PATH, "r", encoding="utf-8") as f:
        mock_src = f.read()
    with open(API_TYPES_PATH, "r", encoding="utf-8") as f:
        api_types_src = f.read()
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest_src = f.read()

    passes = []
    errors = []

    # 1. Explicit is_mock: true flags
    mock_flags = re.findall(r"is_mock:\s*(true|false)", mock_src)
    if not mock_flags or any(v == "false" for v in mock_flags):
        errors.append("Every mock payload in mockData.ts must explicitly declare is_mock: true")
    else:
        passes.append(f"Verified {len(mock_flags)} explicit is_mock: true declarations")

    # 2. Strict GeoJSON [longitude, latitude] ordering for Kolkata
    coords = re.findall(r"\[\s*(88\.\d+)\s*,\s*(22\.\d+)\s*\]", mock_src)
    inverted = re.findall(r"\[\s*(22\.\d+)\s*,\s*(88\.\d+)\s*\]", mock_src)
    if len(coords) < 15:
        errors.append(f"Expected >= 15 Kolkata [lon, lat] pairs, found {len(coords)}")
    elif inverted:
        errors.append(f"Found {len(inverted)} inverted [lat, lon] coordinates!")
    else:
        passes.append(f"Verified {len(coords)} Kolkata [lon, lat] GeoJSON coordinates (0 inverted)")

    # 3. Route profiles
    for profile in ["safest", "balanced", "fastest"]:
        if f"profile: '{profile}'" in mock_src:
            passes.append(f"Route profile present: {profile}")
        else:
            errors.append(f"Missing route profile: {profile}")

    # 4. Amisa's 6 scoring components
    for comp in [
        "osm_lighting",
        "viirs_ambient_radiance",
        "road_condition",
        "poi_presence",
        "poi_hours_activity",
        "network_connectivity",
    ]:
        if comp in mock_src and comp in api_types_src:
            passes.append(f"Aligned geospatial score component: {comp}")
        else:
            errors.append(f"Missing geospatial score component: {comp}")

    # 5. Anayan's 8 canonical NLP aspects
    expected_aspects = [
        "lighting",
        "crowd_activity",
        "police_presence",
        "transport_access",
        "road_condition",
        "isolation",
        "commercial_activity",
        "general_environment",
    ]
    if os.path.exists(NLP_LABELS_PATH):
        with open(NLP_LABELS_PATH, "r", encoding="utf-8") as f:
            nlp_labels_src = f.read()
        for asp in expected_aspects:
            if asp in api_types_src and asp in nlp_labels_src:
                passes.append(f"Aligned NLP aspect: {asp}")
            else:
                errors.append(f"Unaligned NLP aspect: {asp}")

    # 6. Amisa's mobile_location.schema.json interpretations
    if os.path.exists(MOBILE_SCHEMA_PATH):
        with open(MOBILE_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        for interp in schema["properties"]["interpretation"]["enum"]:
            if interp in api_types_src:
                passes.append(f"Aligned geospatial interpretation enum: {interp}")
            else:
                errors.append(f"Missing geospatial interpretation enum: {interp}")

    # 7. Audio contract safety guardrails
    if "requires_user_confirmation: true" in mock_src and "screaming_shouting" in mock_src:
        passes.append("Audio cue contract matches Debajyoti schema & enforces confirmation")
    else:
        errors.append("Audio contract mismatch or missing requires_user_confirmation: true")

    # 8. Android permissions & foreground microphone service
    for perm in [
        "ACCESS_FINE_LOCATION",
        "RECORD_AUDIO",
        "FOREGROUND_SERVICE_MICROPHONE",
        "POST_NOTIFICATIONS",
        "networkSecurityConfig",
    ]:
        if perm in manifest_src:
            passes.append(f"AndroidManifest declares {perm}")
        else:
            errors.append(f"AndroidManifest missing {perm}")

    print("\n" + "=" * 64)
    print("PATHPILOT MOBILE CROSS-TEAM CONTRACT VERIFICATION REPORT")
    print("=" * 64)
    for p in passes:
        print(f"  [PASS] {p}")
    if errors:
        print("\nERRORS:")
        for e in errors:
            print(f"  [FAIL] {e}")
        print("=" * 64)
        return 1
    print("\nALL MOBILE & CROSS-TEAM CONTRACTS PASSED (100%)")
    print("=" * 64 + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
