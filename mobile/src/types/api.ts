/**
 * PathPilot API v1 Contract Specifications
 * Aligned with:
 * - Anayan (docs/nlp/api_contract.md)
 * - Debajyoti (docs/audio/api_contract.json)
 * - Amisa (geospatial/contracts/schemas/mobile_location.schema.json & safety_score.py)
 * - Handbook Section 11 (Routing, Places, Emergency & SOS)
 *
 * Coordinate order strictly WGS84 GeoJSON [longitude, latitude]
 * Distance: meters | Duration: seconds | Timestamps: ISO 8601 with timezone
 */

export type Coordinate = [number, number]; // [longitude, latitude]

export type OpeningStatus = 'reported_open' | 'reported_closed' | 'unknown';

export type SafetyInterpretation =
  | 'insufficient_evidence'
  | 'lower_concern'
  | 'moderate_concern'
  | 'higher_concern';

export type UncertaintyLevel = 'low' | 'moderate' | 'high';

export interface BaseApiResponse {
  schema_version: string;
  generated_at: string; // ISO 8601
  is_mock: boolean;
  warnings?: string[];
}

export interface HealthResponse extends BaseApiResponse {
  status: 'ok' | 'degraded' | 'error';
  service: string;
  version: string;
  timestamp: string;
}

export type RouteProfile = 'safest' | 'balanced' | 'fastest';

/**
 * Matches Amisa's geospatial/scoring/safety_score.py component values (0.0 - 1.0 or null if unknown)
 */
export interface ScoreComponents {
  osm_lighting: number | null;
  viirs_ambient_radiance: number | null;
  road_condition: number | null;
  poi_presence: number;
  poi_hours_activity: number | null;
  network_connectivity: number;
  explanations?: Record<string, string>;
}

export interface AmenitySummary {
  police_count: number;
  hospital_count: number;
  pharmacy_count: number;
  transit_count: number;
  open_count: number;
  closed_count: number;
  unknown_count: number;
}

export interface SourceTimestamps {
  osm_extract_date: string;
  viirs_observation_date: string | null;
  review_corpus_date: string;
  crime_data_period: string | null;
  eta_asia_kolkata?: string;
}

export interface RouteItem {
  id: string;
  corridor_id: string;
  profile: RouteProfile;
  name: string;
  description: string;
  distance_meters: number;
  duration_seconds: number;
  /** Provisional score 0-100; null if evidence coverage < 0.25 */
  estimated_safety_score: number | null;
  interpretation: SafetyInterpretation;
  score_components: ScoreComponents;
  evidence_coverage: number; // 0.0 to 1.0
  uncertainty_level: UncertaintyLevel;
  amenity_summary: AmenitySummary;
  source_timestamps: SourceTimestamps;
  warnings: string[];
  limitations: string[];
  geometry: {
    type: 'LineString';
    coordinates: Coordinate[]; // [longitude, latitude]
  };
}

export interface RouteAlternativesRequest {
  origin: {
    latitude: number;
    longitude: number;
    name?: string;
  };
  destination: {
    latitude: number;
    longitude: number;
    name?: string;
  };
  departure_time?: string; // ISO 8601
}

export interface RouteAlternativesResponse extends BaseApiResponse {
  request_id: string;
  origin: Coordinate;
  destination: Coordinate;
  departure_time: string;
  routes: RouteItem[];
}

export interface AmenityPlace {
  id: string;
  osm_id: string;
  location_id?: string;
  name: string;
  category: 'police' | 'hospital' | 'clinic' | 'pharmacy' | 'transit' | 'commercial';
  location: Coordinate; // [lon, lat]
  distance_meters: number;
  opening_hours_raw?: string | null;
  opening_status: OpeningStatus;
  status_evaluated_at?: string; // ISO 8601
  address?: string;
  contact_phone?: string | null;
  source_dataset: 'osm' | 'official_registry';
  source_date: string;
}

export interface PlacesNearbyResponse extends BaseApiResponse {
  center: Coordinate;
  radius_meters: number;
  total_count: number;
  places: AmenityPlace[];
}

/**
 * Matches Amisa's geospatial/contracts/schemas/mobile_location.schema.json
 */
export interface MobileLocationScore {
  schema_version: '1.0.0';
  location_id: string;
  coordinates_wgs84: Coordinate;
  score: number | null;
  interpretation: SafetyInterpretation;
  component_summary: Record<string, number | null>;
  evidence_coverage: number;
  uncertainty_level: UncertaintyLevel;
  evaluated_at: string;
  scoring_version: string;
  nlp_aspects: Record<
    ReviewAspect,
    {
      sentiment: ReviewSentiment | 'unknown';
      confidence: number | null;
      is_subjective_perception: true;
      is_verified_ground_truth: false;
    }
  >;
  limitations: string[];
}

/**
 * Matches Anayan's ml/nlp/labels.py & docs/nlp/api_contract.md
 */
export type ReviewAspect =
  | 'lighting'
  | 'crowd_activity'
  | 'police_presence'
  | 'transport_access'
  | 'road_condition'
  | 'isolation'
  | 'commercial_activity'
  | 'general_environment';

export type ReviewSentiment = 'positive' | 'negative' | 'neutral';

export interface ReviewInputItem {
  review_id: string;
  text: string;
  source_id: string;
  source_date: string;
  candidate_aspects?: ReviewAspect[];
}

export interface ReviewAnalysisRequest {
  schema_version: '1.0.0';
  location_id: string;
  coordinates?: Coordinate;
  reviews: ReviewInputItem[];
}

export interface ReviewAnalysisResult {
  review_id: string;
  location_id: string;
  aspect: ReviewAspect;
  sentiment: ReviewSentiment;
  confidence: number;
  evidence_text: string;
  source_id: string;
  source_date: string | null;
  anonymised: boolean;
  model_version: string;
  limitations: string[];
}

export interface ReviewAnalysisResponse extends BaseApiResponse {
  location_id: string;
  coordinates?: Coordinate;
  model_version: string;
  model_domain: string;
  results: ReviewAnalysisResult[];
  warnings: string[];
}

/**
 * Matches Debajyoti's docs/audio/api_contract.json
 */
export type AudioCueType =
  | 'screaming_shouting'
  | 'alarm_siren'
  | 'glass_breaking'
  | 'impact_crash'
  | 'background_normal';

export interface DetectedAudioCue {
  cue: AudioCueType;
  confidence: number;
  time_offsets: [number, number];
}

export interface AudioAnalysisResponse extends BaseApiResponse {
  status: 'success' | 'error';
  model_version: string;
  detected_cues: DetectedAudioCue[];
  requires_user_confirmation: true; // Strictly true by policy
  limitations: string[];
  warnings: string[];
}

export interface SosTestRequest {
  origin_coordinates: Coordinate;
  recipients: string[];
  battery_level?: number;
  note?: string;
}

export interface SosResponse extends BaseApiResponse {
  request_id: string;
  status: 'test_confirmed' | 'sent' | 'cancelled' | 'failed';
  timestamp: string;
  recipients_notified: string[];
  message: string;
}
