import {
  MOCK_ROUTES_PARK_STREET_TO_SALT_LAKE,
  MOCK_NEARBY_PLACES,
  VERIFIED_KOLKATA_HELPLINES,
} from '../src/services/mockData';

describe('Mock Fixtures Validity', () => {
  test('Contains up to 3 distinct routes: safest, balanced, fastest', () => {
    expect(MOCK_ROUTES_PARK_STREET_TO_SALT_LAKE.length).toBeLessThanOrEqual(3);
    const profiles = MOCK_ROUTES_PARK_STREET_TO_SALT_LAKE.map((r) => r.profile);
    expect(profiles).toContain('safest');
    expect(profiles).toContain('balanced');
    expect(profiles).toContain('fastest');
  });

  test('Separates score, Amisa components, evidence coverage, uncertainty, and timestamps', () => {
    MOCK_ROUTES_PARK_STREET_TO_SALT_LAKE.forEach((route) => {
      expect(route.estimated_safety_score).toBeDefined();
      expect(route.score_components).toHaveProperty('osm_lighting');
      expect(route.score_components).toHaveProperty('viirs_ambient_radiance');
      expect(route.score_components).toHaveProperty('road_condition');
      expect(route.score_components).toHaveProperty('poi_presence');
      expect(route.score_components).toHaveProperty('poi_hours_activity');
      expect(route.score_components).toHaveProperty('network_connectivity');
      expect(route.evidence_coverage).toBeGreaterThanOrEqual(0.0);
      expect(route.evidence_coverage).toBeLessThanOrEqual(1.0);
      expect(route.source_timestamps.osm_extract_date).toBeDefined();
      expect(route.warnings.length).toBeGreaterThan(0);
    });
  });

  test('Preserves unknown opening_status for missing OSM opening_hours', () => {
    const unknownPlaces = MOCK_NEARBY_PLACES.filter((p) => p.opening_status === 'unknown');
    expect(unknownPlaces.length).toBeGreaterThan(0);
    unknownPlaces.forEach((p) => {
      expect(p.opening_hours_raw).toBeNull();
    });
  });

  test('Verified Kolkata helplines include 1091 and 112', () => {
    const phones = VERIFIED_KOLKATA_HELPLINES.map((h) => h.phone);
    expect(phones).toContain('1091');
    expect(phones).toContain('112');
    VERIFIED_KOLKATA_HELPLINES.forEach((hl) => {
      expect(hl.isVerified).toBe(true);
    });
  });
});
