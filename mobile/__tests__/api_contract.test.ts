/**
 * PathPilot Mobile API Contract Unit Tests
 * Validates payloads against:
 * - Anayan (docs/nlp/api_contract.md)
 * - Debajyoti (docs/audio/api_contract.json)
 * - Amisa (geospatial/contracts/schemas/mobile_location.schema.json)
 * - Handbook Section 11
 */

import {
  MOCK_ROUTE_ALTERNATIVES_RESPONSE,
  MOCK_PLACES_NEARBY_RESPONSE,
  MOCK_REVIEW_ANALYSIS_RESPONSE,
  MOCK_AUDIO_ANALYSIS_RESPONSE,
  MOCK_SOS_TEST_RESPONSE,
  MOCK_MOBILE_LOCATION_SCORE,
} from '../src/services/mockData';

describe('API Contract Compliance', () => {
  test('All mock responses explicitly flag is_mock: true', () => {
    expect(MOCK_ROUTE_ALTERNATIVES_RESPONSE.is_mock).toBe(true);
    expect(MOCK_PLACES_NEARBY_RESPONSE.is_mock).toBe(true);
    expect(MOCK_REVIEW_ANALYSIS_RESPONSE.is_mock).toBe(true);
    expect(MOCK_AUDIO_ANALYSIS_RESPONSE.is_mock).toBe(true);
    expect(MOCK_SOS_TEST_RESPONSE.is_mock).toBe(true);
  });

  test('GeoJSON coordinates strictly follow [longitude, latitude] order for Kolkata', () => {
    const origin = MOCK_ROUTE_ALTERNATIVES_RESPONSE.origin;
    expect(origin[0]).toBeGreaterThan(88.0);
    expect(origin[0]).toBeLessThan(88.6);
    expect(origin[1]).toBeGreaterThan(22.4);
    expect(origin[1]).toBeLessThan(22.7);

    MOCK_ROUTE_ALTERNATIVES_RESPONSE.routes.forEach((route) => {
      route.geometry.coordinates.forEach((coord) => {
        expect(coord[0]).toBeGreaterThan(88.0);
        expect(coord[0]).toBeLessThan(88.6);
        expect(coord[1]).toBeGreaterThan(22.4);
        expect(coord[1]).toBeLessThan(22.7);
      });
    });
  });

  test('NLP response aligns with Anayan docs/nlp/api_contract.md', () => {
    expect(MOCK_REVIEW_ANALYSIS_RESPONSE.results.length).toBeGreaterThan(0);
    expect(MOCK_REVIEW_ANALYSIS_RESPONSE.model_domain).toBeDefined();
    MOCK_REVIEW_ANALYSIS_RESPONSE.results.forEach((item) => {
      expect(item.anonymised).toBe(true);
      expect(['positive', 'negative', 'neutral']).toContain(item.sentiment);
      expect(item.limitations.length).toBeGreaterThan(0);
    });
  });

  test('Audio response aligns with Debajyoti docs/audio/api_contract.json', () => {
    expect(MOCK_AUDIO_ANALYSIS_RESPONSE.requires_user_confirmation).toBe(true);
    expect(Array.isArray(MOCK_AUDIO_ANALYSIS_RESPONSE.detected_cues)).toBe(true);
    expect(MOCK_AUDIO_ANALYSIS_RESPONSE.limitations.length).toBeGreaterThan(0);
  });

  test('Mobile location contract aligns with Amisa mobile_location.schema.json', () => {
    expect(MOCK_MOBILE_LOCATION_SCORE.schema_version).toBe('1.0.0');
    expect(MOCK_MOBILE_LOCATION_SCORE.location_id).toMatch(/^kolkata_seg_[a-z]+_[0-9]+_[0-9]+$/);
    expect(Object.keys(MOCK_MOBILE_LOCATION_SCORE.nlp_aspects)).toHaveLength(8);
    Object.values(MOCK_MOBILE_LOCATION_SCORE.nlp_aspects).forEach((entry) => {
      expect(entry.is_subjective_perception).toBe(true);
      expect(entry.is_verified_ground_truth).toBe(false);
    });
  });
});
