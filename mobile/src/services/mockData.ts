import {
  RouteAlternativesResponse,
  PlacesNearbyResponse,
  ReviewAnalysisResponse,
  AudioAnalysisResponse,
  SosResponse,
  RouteItem,
  AmenityPlace,
  MobileLocationScore,
} from '../types/api';
import { VerifiedHelpline } from '../types/emergency';

export const KOLKATA_LANDMARKS = [
  {
    name: 'Park Street Metro (Mother Teresa Sarani)',
    location_id: 'kmc_ward_063_park_street',
    coordinate: [88.3516, 22.5535] as [number, number],
  },
  {
    name: 'Esplanade Metro & Transit Hub',
    location_id: 'kolkata_cor_esplanade',
    coordinate: [88.3516, 22.5645] as [number, number],
  },
  {
    name: 'Nightingale Hospital / Shakespeare Sarani',
    location_id: 'kolkata_cor_shakespeare_sarani',
    coordinate: [88.3515, 22.5460] as [number, number],
  },
  {
    name: 'Victoria Memorial / Maidan Crossing',
    location_id: 'kolkata_cor_maidan',
    coordinate: [88.3426, 22.5448] as [number, number],
  },
  {
    name: 'Salt Lake Sector V (IT Hub)',
    location_id: 'kolkata_cor_salt_lake_sec_v',
    coordinate: [88.4326, 22.5769] as [number, number],
  },
  {
    name: 'Sealdah Railway Station',
    location_id: 'kolkata_cor_sealdah',
    coordinate: [88.3719, 22.5678] as [number, number],
  },
  {
    name: 'Kalighat / Gariahat Crossing',
    location_id: 'kolkata_cor_kalighat',
    coordinate: [88.3463, 22.5209] as [number, number],
  },
];

export const MOCK_ROUTES_PARK_STREET_TO_SALT_LAKE: RouteItem[] = [
  {
    id: 'route_kol_safest_01',
    corridor_id: 'kolkata_cor_park_street',
    profile: 'safest',
    name: 'Via AJC Bose Rd & EM Bypass',
    description:
      'Prioritises continuous commercial frontage, 24/7 hospital & pharmacy access, and active Kolkata Police booths.',
    distance_meters: 11400,
    duration_seconds: 1980,
    estimated_safety_score: 82.4,
    interpretation: 'lower_concern',
    score_components: {
      osm_lighting: 0.92,
      viirs_ambient_radiance: 0.79,
      road_condition: 0.88,
      poi_presence: 0.89,
      poi_hours_activity: 0.85,
      network_connectivity: 0.91,
      explanations: {
        osm_lighting: "OSM lit='yes' mapped along major AJC Bose Rd & Bypass frontage.",
        viirs_ambient_radiance:
          'Coarse 450 m VIIRS nighttime radiance; reflects regional brightness, not individual streetlights.',
        road_condition: "Observed OSM surface='asphalt', sidewalk='both'.",
        poi_presence: '14 mapped OSM POIs within 200 m (POI count alone does not guarantee safety).',
        poi_hours_activity:
          '14 reported_open vs 2 reported_closed among 16 POIs with known schedules (schedule metadata, not live confirmation).',
        network_connectivity: 'High intersection density with multiple active transit exits.',
      },
    },
    evidence_coverage: 0.91,
    uncertainty_level: 'low',
    amenity_summary: {
      police_count: 3,
      hospital_count: 2,
      pharmacy_count: 6,
      transit_count: 8,
      open_count: 14,
      closed_count: 2,
      unknown_count: 5,
    },
    source_timestamps: {
      osm_extract_date: '2026-11-18T10:00:00+05:30',
      viirs_observation_date: '2025-12-01T00:00:00+05:30',
      review_corpus_date: '2026-11-10T18:30:00+05:30',
      crime_data_period: 'NCRB 2021-2023 (District Scale Only — Excluded from Segment Score)',
      eta_asia_kolkata: '2026-12-06T20:00:00+05:30',
    },
    warnings: [
      'VIIRS Black Marble is ~450-500 m satellite radiance, not proof of pedestrian-level street lighting.',
      'OSM opening hours reflect listed schedules at estimated ETA, not live store confirmation.',
    ],
    limitations: [
      'Provisional spatial-evidence score only; no empirically calibrated road-level safety ground truth exists.',
    ],
    geometry: {
      type: 'LineString',
      coordinates: [
        [88.3516, 22.5535],
        [88.3610, 22.5490],
        [88.3750, 22.5470],
        [88.3980, 22.5520],
        [88.4060, 22.5680],
        [88.4200, 22.5740],
        [88.4326, 22.5769],
      ],
    },
  },
  {
    id: 'route_kol_balanced_02',
    corridor_id: 'kolkata_cor_cit_beleghata',
    profile: 'balanced',
    name: 'Via CIT Road & Beleghata Main Rd',
    description:
      'Balanced compromise between travel time and residential/transit corridor evidence.',
    distance_meters: 10200,
    duration_seconds: 1800,
    estimated_safety_score: 68.5,
    interpretation: 'lower_concern',
    score_components: {
      osm_lighting: 0.72,
      viirs_ambient_radiance: 0.70,
      road_condition: 0.74,
      poi_presence: 0.75,
      poi_hours_activity: 0.69,
      network_connectivity: 0.81,
    },
    evidence_coverage: 0.78,
    uncertainty_level: 'moderate',
    amenity_summary: {
      police_count: 2,
      hospital_count: 1,
      pharmacy_count: 4,
      transit_count: 6,
      open_count: 9,
      closed_count: 4,
      unknown_count: 8,
    },
    source_timestamps: {
      osm_extract_date: '2026-11-18T10:00:00+05:30',
      viirs_observation_date: '2025-12-01T00:00:00+05:30',
      review_corpus_date: '2026-11-10T18:30:00+05:30',
      crime_data_period: 'NCRB 2021-2023 (District Scale Only — Excluded from Segment Score)',
      eta_asia_kolkata: '2026-12-06T20:00:00+05:30',
    },
    warnings: [
      'Beleghata stretch contains 8 POIs with missing OSM opening_hours (explicitly marked unknown).',
    ],
    limitations: [
      'Provisional spatial-evidence score only; missing OSM lighting tags lower evidence coverage.',
    ],
    geometry: {
      type: 'LineString',
      coordinates: [
        [88.3516, 22.5535],
        [88.3650, 22.5590],
        [88.3770, 22.5630],
        [88.3950, 22.5660],
        [88.4120, 22.5720],
        [88.4326, 22.5769],
      ],
    },
  },
  {
    id: 'route_kol_fastest_03',
    corridor_id: 'kolkata_cor_bowbazar_sealdah',
    profile: 'fastest',
    name: 'Via Bowbazar & Sealdah Flyover',
    description:
      'Fastest estimated duration; passes lower evening shop coverage near warehouse alleys.',
    distance_meters: 9500,
    duration_seconds: 1620,
    estimated_safety_score: 52.0,
    interpretation: 'moderate_concern',
    score_components: {
      osm_lighting: null,
      viirs_ambient_radiance: 0.64,
      road_condition: 0.58,
      poi_presence: 0.61,
      poi_hours_activity: 0.42,
      network_connectivity: 0.72,
    },
    evidence_coverage: 0.56,
    uncertainty_level: 'high',
    amenity_summary: {
      police_count: 1,
      hospital_count: 1,
      pharmacy_count: 2,
      transit_count: 4,
      open_count: 5,
      closed_count: 7,
      unknown_count: 9,
    },
    source_timestamps: {
      osm_extract_date: '2026-11-18T10:00:00+05:30',
      viirs_observation_date: '2025-12-01T00:00:00+05:30',
      review_corpus_date: '2026-11-10T18:30:00+05:30',
      crime_data_period: 'NCRB 2021-2023 (District Scale Only — Excluded from Segment Score)',
      eta_asia_kolkata: '2026-12-06T20:00:00+05:30',
    },
    warnings: [
      'Fastest profile prioritizes travel duration over evidence density.',
      'OSM lit tags missing on 44% of segments (treated as unknown, not presumed safe).',
    ],
    limitations: [
      'Higher uncertainty due to sparse evening schedule tags and missing OSM lighting metadata.',
    ],
    geometry: {
      type: 'LineString',
      coordinates: [
        [88.3516, 22.5535],
        [88.3580, 22.5610],
        [88.3690, 22.5670],
        [88.3880, 22.5710],
        [88.4100, 22.5740],
        [88.4326, 22.5769],
      ],
    },
  },
];

export const MOCK_ROUTE_ALTERNATIVES_RESPONSE: RouteAlternativesResponse = {
  schema_version: '1.0.0',
  generated_at: new Date().toISOString(),
  is_mock: true,
  request_id: 'req_mock_kol_001',
  origin: [88.3516, 22.5535],
  destination: [88.4326, 22.5769],
  departure_time: new Date().toISOString(),
  routes: MOCK_ROUTES_PARK_STREET_TO_SALT_LAKE,
  warnings: [
    'is_mock=true: synthetic route fixture aligned with Amisa Kolkata OSM & scoring schema.',
    'PathPilot never guarantees safety; review evidence and source timestamps carefully.',
  ],
};

/**
 * Real Kolkata OSM POIs extracted directly from data/geospatial/osm/kolkata_district_pois.geojson
 */
export const MOCK_NEARBY_PLACES: AmenityPlace[] = [
  {
    id: 'place_osm_9911020617',
    osm_id: 'node/9911020617',
    location_id: 'kolkata_seg_way_397796148_0',
    name: 'Maidan Police Station',
    category: 'police',
    location: [88.3471124, 22.5420279],
    distance_meters: 420,
    opening_hours_raw: null,
    opening_status: 'unknown', // Missing OSM opening_hours strictly preserved as unknown
    status_evaluated_at: new Date().toISOString(),
    address: 'Maidan / Park Street Approach, Kolkata',
    contact_phone: '1091', // Verified Lalbazar helpline reference only; OSM phone is null
    source_dataset: 'osm',
    source_date: '2026-11-18',
  },
  {
    id: 'place_osm_7050974464',
    osm_id: 'node/7050974464',
    location_id: 'kolkata_seg_way_994897402_0',
    name: 'Nightingale Hospital',
    category: 'hospital',
    location: [88.3515425, 22.546022],
    distance_meters: 310,
    opening_hours_raw: '24/7',
    opening_status: 'reported_open',
    status_evaluated_at: new Date().toISOString(),
    address: 'Shakespeare Sarani, Kolkata',
    contact_phone: '03335005949', // Exact phone from OSM record
    source_dataset: 'osm',
    source_date: '2026-11-18',
  },
  {
    id: 'place_osm_7052489793',
    osm_id: 'node/7052489793',
    name: 'Plaza Medico',
    category: 'pharmacy',
    location: [88.3514472, 22.5450797],
    distance_meters: 380,
    opening_hours_raw: null,
    opening_status: 'unknown',
    status_evaluated_at: new Date().toISOString(),
    address: 'Shakespeare Sarani, Kolkata',
    contact_phone: null,
    source_dataset: 'osm',
    source_date: '2026-11-18',
  },
  {
    id: 'place_osm_6574090434',
    osm_id: 'node/6574090434',
    name: 'Apollo Pharmacy (24/7)',
    category: 'pharmacy',
    location: [88.3588855, 22.4756858],
    distance_meters: 620,
    opening_hours_raw: '24/7',
    opening_status: 'reported_open',
    status_evaluated_at: new Date().toISOString(),
    address: 'Kolkata South Corridor',
    contact_phone: null,
    source_dataset: 'osm',
    source_date: '2026-11-18',
  },
  {
    id: 'place_osm_6135361873',
    osm_id: 'node/6135361873',
    name: 'Camac Street / AJC Bose Rd Crossing',
    category: 'transit',
    location: [88.3518671, 22.5415351],
    distance_meters: 480,
    opening_hours_raw: null,
    opening_status: 'unknown',
    status_evaluated_at: new Date().toISOString(),
    address: 'AJC Bose Road Crossing, Kolkata',
    contact_phone: null,
    source_dataset: 'osm',
    source_date: '2026-11-18',
  },
  {
    id: 'place_osm_6138458222',
    osm_id: 'node/6138458222',
    name: 'Calcutta Digital',
    category: 'commercial',
    location: [88.3508389, 22.5471227],
    distance_meters: 240,
    opening_hours_raw: 'Mo-Fr 09:00-19:00; Sa 10:00-17:00',
    opening_status: 'reported_closed', // When evaluated late evening
    status_evaluated_at: new Date().toISOString(),
    address: 'Ho Chi Minh Sarani, Kolkata',
    contact_phone: '+91-90077-11961',
    source_dataset: 'osm',
    source_date: '2026-11-18',
  },
];

export const MOCK_PLACES_NEARBY_RESPONSE: PlacesNearbyResponse = {
  schema_version: '1.0.0',
  generated_at: new Date().toISOString(),
  is_mock: true,
  center: [88.3516, 22.5535],
  radius_meters: 1500,
  total_count: MOCK_NEARBY_PLACES.length,
  places: MOCK_NEARBY_PLACES,
  warnings: [
    'Opening hours evaluated from OSM schedule metadata at ETA, not live verification.',
    'Unknown status indicates missing or unparseable OSM opening_hours tags, not closure.',
  ],
};

/**
 * Matches Amisa's geospatial/contracts/schemas/mobile_location.schema.json
 */
export const MOCK_MOBILE_LOCATION_SCORE: MobileLocationScore = {
  schema_version: '1.0.0',
  location_id: 'kolkata_seg_way_397796148_0',
  coordinates_wgs84: [88.3516, 22.5535],
  score: 82.4,
  interpretation: 'lower_concern',
  component_summary: {
    osm_lighting: 0.92,
    viirs_ambient_radiance: 0.79,
    road_condition: 0.88,
    poi_presence: 0.89,
    poi_hours_activity: 0.85,
    network_connectivity: 0.91,
  },
  evidence_coverage: 0.91,
  uncertainty_level: 'low',
  evaluated_at: '2026-12-06T20:00:00+05:30',
  scoring_version: '1.0.0',
  nlp_aspects: {
    lighting: {
      sentiment: 'positive',
      confidence: 0.89,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
    crowd_activity: {
      sentiment: 'positive',
      confidence: 0.91,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
    police_presence: {
      sentiment: 'positive',
      confidence: 0.84,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
    transport_access: {
      sentiment: 'positive',
      confidence: 0.88,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
    road_condition: {
      sentiment: 'negative',
      confidence: 0.82,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
    isolation: {
      sentiment: 'unknown',
      confidence: null,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
    commercial_activity: {
      sentiment: 'positive',
      confidence: 0.86,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
    general_environment: {
      sentiment: 'neutral',
      confidence: 0.74,
      is_subjective_perception: true,
      is_verified_ground_truth: false,
    },
  },
  limitations: [
    'Provisional spatial-evidence score only; no empirically calibrated road-level safety ground truth exists.',
    'Review aspects are subjective perceptions, not verified facts.',
  ],
};

/**
 * Matches Anayan's docs/nlp/mock_reviews_analyse_response.json
 */
export const MOCK_REVIEW_ANALYSIS_RESPONSE: ReviewAnalysisResponse = {
  schema_version: '1.0.0',
  generated_at: new Date().toISOString(),
  location_id: 'kmc_ward_063_park_street',
  coordinates: [88.3516, 22.5535],
  model_version: 'pathpilot-distilroberta-base-absa-v2.0.0',
  model_domain: 'mock_contract_fixture',
  is_mock: true,
  results: [
    {
      review_id: 'mock_rev_001',
      location_id: 'kmc_ward_063_park_street',
      aspect: 'lighting',
      sentiment: 'positive',
      confidence: 0.89,
      evidence_text:
        'Bright street lamps along the main Park Street frontage near the metro exit.',
      source_id: 'mock_fixture',
      source_date: '2026-11-10T18:30:00+05:30',
      anonymised: true,
      model_version: 'mock-fixture-v1.0.0',
      limitations: [
        'MOCK FIXTURE DATA FOR UI/GEOSPATIAL INTEGRATION TESTING ONLY.',
        'Review-derived aspect/sentiment reflects subjective perceptions, not verified safety facts.',
        'Does not compute or guarantee route safety.',
      ],
    },
    {
      review_id: 'mock_rev_002',
      location_id: 'kmc_ward_063_park_street',
      aspect: 'road_condition',
      sentiment: 'negative',
      confidence: 0.82,
      evidence_text: 'Side lane pavement is uneven near ongoing utility work.',
      source_id: 'mock_fixture',
      source_date: '2026-11-08T20:15:00+05:30',
      anonymised: true,
      model_version: 'mock-fixture-v1.0.0',
      limitations: [
        'MOCK FIXTURE DATA FOR UI/GEOSPATIAL INTEGRATION TESTING ONLY.',
        'Review-derived aspect/sentiment reflects subjective perceptions, not verified safety facts.',
        'Does not compute or guarantee route safety.',
      ],
    },
    {
      review_id: 'mock_rev_003',
      location_id: 'kmc_ward_063_park_street',
      aspect: 'crowd_activity',
      sentiment: 'positive',
      confidence: 0.91,
      evidence_text:
        'Steady evening foot traffic near restaurants, metro gates, and bus stops.',
      source_id: 'mock_fixture',
      source_date: '2026-11-12T21:00:00+05:30',
      anonymised: true,
      model_version: 'mock-fixture-v1.0.0',
      limitations: [
        'Review-derived aspect/sentiment reflects subjective perceptions, not verified safety facts.',
      ],
    },
    {
      review_id: 'mock_rev_004',
      location_id: 'kmc_ward_063_park_street',
      aspect: 'police_presence',
      sentiment: 'positive',
      confidence: 0.85,
      evidence_text: 'Traffic kiosk and patrol visibility near the major 7-Point and Park St crossings.',
      source_id: 'mock_fixture',
      source_date: '2026-11-14T22:10:00+05:30',
      anonymised: true,
      model_version: 'mock-fixture-v1.0.0',
      limitations: [
        'Review-derived aspect/sentiment reflects subjective perceptions, not verified safety facts.',
      ],
    },
    {
      review_id: 'mock_rev_005',
      location_id: 'kmc_ward_063_park_street',
      aspect: 'transport_access',
      sentiment: 'positive',
      confidence: 0.88,
      evidence_text: 'Metro, yellow taxis, and app-based rides are easily accessible on the main road.',
      source_id: 'mock_fixture',
      source_date: '2026-11-15T19:45:00+05:30',
      anonymised: true,
      model_version: 'mock-fixture-v1.0.0',
      limitations: [
        'Review-derived aspect/sentiment reflects subjective perceptions, not verified safety facts.',
      ],
    },
  ],
  warnings: [
    'is_mock=true: synthetic contract fixture for integration testing only; not real Kolkata review data.',
  ],
};

/**
 * Matches Debajyoti's ml/audio/fixtures/mock_audio_analysis_response.json
 */
export const MOCK_AUDIO_ANALYSIS_RESPONSE: AudioAnalysisResponse = {
  status: 'success',
  is_mock: true,
  model_version: 'v1.1.0-resnet-se-attention-mock',
  schema_version: '1.0.0',
  generated_at: new Date().toISOString(),
  detected_cues: [
    {
      cue: 'screaming_shouting',
      confidence: 0.8842,
      time_offsets: [0.0, 3.0],
    },
  ],
  requires_user_confirmation: true, // Strictly immutable
  limitations: [
    'Acoustic cues are statistical sound classifications, not proof of danger, crime, or distress.',
    'Model does NOT detect assault, intent, or domestic violence.',
    'Accuracy may degrade under heavy wind, traffic rumble, or low-cost microphone clipping.',
    'Advisory assistance only; requires explicit user confirmation before taking any action.',
    'Audio alone never triggers SOS or emergency contact notifications.',
  ],
  warnings: ['Payload generated in mock mode for mobile UI integration testing.'],
};

export const MOCK_SOS_TEST_RESPONSE: SosResponse = {
  schema_version: '1.0.0',
  generated_at: new Date().toISOString(),
  is_mock: true,
  request_id: 'sos_mock_test_8819',
  status: 'test_confirmed',
  timestamp: new Date().toISOString(),
  recipients_notified: [
    'Primary Guardian (Test Mode)',
    'Secondary Contact (Test Mode)',
  ],
  message:
    'DEMO TEST SOS CONFIRMED: Test payload verified by backend/mock gateway. No real police dispatch or SMS was sent.',
};

export const VERIFIED_KOLKATA_HELPLINES: VerifiedHelpline[] = [
  {
    id: 'help_women_1091',
    title: 'Women Helpline (Kolkata Police)',
    phone: '1091',
    organization: 'Kolkata Police Headquarters, Lalbazar',
    availableHours: '24/7 Toll Free',
    verificationSource: 'Official Kolkata Police Portal',
    isVerified: true,
  },
  {
    id: 'help_national_emergency',
    title: 'National Emergency Response (ERSS)',
    phone: '112',
    organization: 'Ministry of Home Affairs / WB Police',
    availableHours: '24/7 Integrated Police/Fire/Ambulance',
    verificationSource: 'National ERSS 112 Portal',
    isVerified: true,
  },
  {
    id: 'help_lalbazar_control',
    title: 'Lalbazar Police Control Room',
    phone: '+91 33 2214 3230',
    organization: 'Kolkata Police Central Control',
    availableHours: '24/7 Direct Desk',
    verificationSource: 'Kolkata Police Official Directory',
    isVerified: true,
  },
  {
    id: 'help_childline',
    title: 'Childline & Young Women Support',
    phone: '1098',
    organization: 'Ministry of Women and Child Development',
    availableHours: '24/7 Toll Free',
    verificationSource: 'WCD Official Directory',
    isVerified: true,
  },
];
