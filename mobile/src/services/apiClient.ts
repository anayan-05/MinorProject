import {
  AmenityPlace,
  AudioAnalysisResponse,
  Coordinate,
  HealthResponse,
  PlacesNearbyResponse,
  ReviewAnalysisRequest,
  ReviewAnalysisResponse,
  RouteAlternativesRequest,
  RouteAlternativesResponse,
  RouteItem,
  RouteProfile,
  SafetyInterpretation,
  SosResponse,
  SosTestRequest,
  UncertaintyLevel,
} from '../types/api';
import {
  MOCK_AUDIO_ANALYSIS_RESPONSE,
  MOCK_PLACES_NEARBY_RESPONSE,
  MOCK_REVIEW_ANALYSIS_RESPONSE,
  MOCK_ROUTE_ALTERNATIVES_RESPONSE,
  MOCK_SOS_TEST_RESPONSE,
} from './mockData';

export interface QaSimulationFlags {
  simulateOffline: boolean;
  simulateApiError: boolean;
  simulateNoRoute: boolean;
  simulateStaleData: boolean;
}

export interface ApiClientConfig {
  baseUrl: string;
  isMockMode: boolean;
  timeoutMs: number;
  qaFlags: QaSimulationFlags;
}

export const DEFAULT_API_CONFIG: ApiClientConfig = {
  // Works directly with `adb reverse tcp:8000 tcp:8000` over USB debugging
  baseUrl: 'http://localhost:8000/api/v1',
  isMockMode: true,
  timeoutMs: 12000,
  qaFlags: {
    simulateOffline: false,
    simulateApiError: false,
    simulateNoRoute: false,
    simulateStaleData: false,
  },
};

function mapBackendProfile(raw: string | undefined): RouteProfile {
  if (raw === 'safest_estimated' || raw === 'safest') return 'safest';
  if (raw === 'fastest') return 'fastest';
  return 'balanced';
}

function mapUncertaintyLevel(raw: string | undefined): UncertaintyLevel {
  if (raw === 'low') return 'low';
  if (raw === 'high') return 'high';
  return 'moderate';
}

function mapSafetyInterpretation(
  score100: number | null,
  coverage: number
): SafetyInterpretation {
  if (score100 === null || coverage < 0.25) return 'insufficient_evidence';
  if (score100 >= 65) return 'lower_concern';
  if (score100 >= 40) return 'moderate_concern';
  return 'higher_concern';
}

function mapPlaceCategory(
  raw: string | undefined
): AmenityPlace['category'] {
  if (raw === 'police' || raw === 'hospital' || raw === 'clinic' || raw === 'pharmacy') {
    return raw;
  }
  if (raw === 'bus_stop' || raw === 'metro_station' || raw === 'transit') {
    return 'transit';
  }
  return 'commercial';
}

class PathPilotApiClient {
  private config: ApiClientConfig;

  constructor(initialConfig: Partial<ApiClientConfig> = {}) {
    this.config = {
      ...DEFAULT_API_CONFIG,
      ...initialConfig,
      qaFlags: { ...DEFAULT_API_CONFIG.qaFlags, ...(initialConfig.qaFlags || {}) },
    };
  }

  public updateConfig(newConfig: Partial<ApiClientConfig>) {
    this.config = {
      ...this.config,
      ...newConfig,
      qaFlags: { ...this.config.qaFlags, ...(newConfig.qaFlags || {}) },
    };
  }

  public getConfig(): ApiClientConfig {
    return { ...this.config, qaFlags: { ...this.config.qaFlags } };
  }

  public setMockMode(enabled: boolean) {
    this.config.isMockMode = enabled;
  }

  public setQaFlag(flag: keyof QaSimulationFlags, value: boolean) {
    this.config.qaFlags[flag] = value;
  }

  private async fetchWithTimeout<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    if (this.config.qaFlags.simulateOffline) {
      throw new Error('Network offline (simulated)');
    }
    if (this.config.qaFlags.simulateApiError) {
      throw new Error('API Error [503]: Service Unavailable (simulated)');
    }

    const url = `${this.config.baseUrl}${endpoint}`;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.config.timeoutMs);

    try {
      const headers: Record<string, string> = {
        Accept: 'application/json',
        ...((options.headers as Record<string, string>) || {}),
      };
      if (!(options.body instanceof FormData) && !headers['Content-Type']) {
        headers['Content-Type'] = 'application/json';
      }

      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
        headers,
      });

      clearTimeout(timer);

      if (!response.ok) {
        throw new Error(`API Error [${response.status}]: ${response.statusText}`);
      }

      return (await response.json()) as T;
    } catch (err: any) {
      clearTimeout(timer);
      if (err?.name === 'AbortError') {
        throw new Error(`Request timed out after ${this.config.timeoutMs}ms`);
      }
      throw err;
    }
  }

  public async getHealth(): Promise<HealthResponse> {
    if (this.config.qaFlags.simulateOffline) {
      return {
        schema_version: '1.0.0',
        generated_at: new Date().toISOString(),
        is_mock: true,
        status: 'error',
        service: 'Offline — Network Unreachable',
        version: '1.0.0',
        timestamp: new Date().toISOString(),
        warnings: ['Simulated offline mode is active.'],
      };
    }
    if (this.config.qaFlags.simulateApiError) {
      throw new Error('API Error [503]: Backend health check failed (simulated)');
    }
    if (this.config.isMockMode) {
      return {
        schema_version: '1.0.0',
        generated_at: new Date().toISOString(),
        is_mock: true,
        status: 'ok',
        service: 'PathPilot Mock Engine (Local Device)',
        version: '1.0.0',
        timestamp: new Date().toISOString(),
        warnings: ['Mock mode active: real backend not contacted.'],
      };
    }

    const raw = await this.fetchWithTimeout<any>('/health');
    return {
      schema_version: raw.schema_version || '1.0.0',
      generated_at: raw.generated_at || new Date().toISOString(),
      is_mock: Boolean(raw.is_mock),
      status: raw.status || 'ok',
      service: raw.service || 'PathPilot FastAPI Backend',
      version: raw.version || raw.engine_version || '1.0.0',
      timestamp: raw.timestamp || raw.generated_at || new Date().toISOString(),
      warnings: raw.warnings || [],
    };
  }

  private normalizeRoutesResponse(
    raw: any,
    req: RouteAlternativesRequest
  ): RouteAlternativesResponse {
    const reqOrigin: Coordinate = [req.origin.longitude, req.origin.latitude];
    const reqDest: Coordinate = [req.destination.longitude, req.destination.latitude];

    const originCoord: Coordinate = Array.isArray(raw?.origin)
      ? raw.origin
      : Array.isArray(raw?.origin?.snapped)
        ? raw.origin.snapped
        : reqOrigin;
    const destCoord: Coordinate = Array.isArray(raw?.destination)
      ? raw.destination
      : Array.isArray(raw?.destination?.snapped)
        ? raw.destination.snapped
        : reqDest;

    const routes: RouteItem[] = (raw?.routes || []).map((r: any, idx: number) => {
      // Already in mobile RouteItem format
      if (typeof r.distance_meters === 'number' && typeof r.duration_seconds === 'number') {
        return r as RouteItem;
      }

      const rawScore = r.estimated_safety_score;
      const score100 =
        typeof rawScore === 'number'
          ? rawScore <= 1.0
            ? Math.round(rawScore * 1000) / 10
            : Math.round(rawScore * 10) / 10
          : null;
      const coverage = typeof r.evidence_coverage === 'number' ? r.evidence_coverage : 0;
      const profile = mapBackendProfile(r.profile);
      const counts = r.open_closed_unknown_counts || {};
      const amen = r.amenity_summary || {};
      const comp = r.score_components || {};

      return {
        id: r.id || r.route_id || `route_${idx + 1}`,
        corridor_id: r.corridor_id || `kolkata_route_${profile}`,
        profile,
        name:
          r.name ||
          (profile === 'safest'
            ? 'Safest Estimated Corridor'
            : profile === 'fastest'
              ? 'Fastest Estimated Route'
              : 'Balanced Route'),
        description:
          r.description ||
          `Estimated via Kolkata pedestrian OSM graph (${r.profile || profile} profile).`,
        distance_meters: Number(r.distance_m ?? r.distance_meters ?? 0),
        duration_seconds: Number(r.duration_s ?? r.duration_seconds ?? 0),
        estimated_safety_score: score100,
        interpretation: r.interpretation || mapSafetyInterpretation(score100, coverage),
        score_components: {
          osm_lighting:
            typeof comp.osm_lighting === 'number'
              ? comp.osm_lighting
              : typeof comp.lit_known_ratio === 'number'
                ? comp.lit_known_ratio
                : null,
          viirs_ambient_radiance:
            typeof comp.viirs_ambient_radiance === 'number'
              ? comp.viirs_ambient_radiance
              : null,
          road_condition:
            typeof comp.road_condition === 'number'
              ? comp.road_condition
              : typeof comp.sidewalk_known_ratio === 'number'
                ? comp.sidewalk_known_ratio
                : null,
          poi_presence:
            typeof comp.poi_presence === 'number'
              ? comp.poi_presence
              : Math.min(1, Number(amen.essential_total || 0) / 10),
          poi_hours_activity:
            typeof comp.poi_hours_activity === 'number'
              ? comp.poi_hours_activity
              : typeof comp.open_hours_ratio === 'number'
                ? comp.open_hours_ratio
                : null,
          network_connectivity:
            typeof comp.network_connectivity === 'number' ? comp.network_connectivity : 0.5,
          explanations: comp.explanations,
        },
        evidence_coverage: coverage,
        uncertainty_level: mapUncertaintyLevel(r.uncertainty_level),
        amenity_summary: {
          police_count: Number(amen.police_count ?? amen.police ?? 0),
          hospital_count: Number(amen.hospital_count ?? amen.hospital ?? 0),
          pharmacy_count: Number(amen.pharmacy_count ?? amen.pharmacy ?? 0),
          transit_count: Number(
            amen.transit_count ?? Number(amen.bus_stop || 0) + Number(amen.metro_station || 0)
          ),
          open_count: Number(counts.reported_open ?? amen.open_count ?? 0),
          closed_count: Number(counts.reported_closed ?? amen.closed_count ?? 0),
          unknown_count: Number(counts.unknown ?? amen.unknown_count ?? 0),
        },
        source_timestamps: {
          osm_extract_date:
            r.source_timestamps?.osm_extract_date ||
            r.source_timestamps?.roads_extraction_date_utc ||
            new Date().toISOString(),
          viirs_observation_date: r.source_timestamps?.viirs_observation_date ?? null,
          review_corpus_date:
            r.source_timestamps?.review_corpus_date || new Date().toISOString(),
          crime_data_period: r.source_timestamps?.crime_data_period ?? null,
          eta_asia_kolkata: r.eta_iso || r.source_timestamps?.eta_asia_kolkata,
        },
        warnings: r.warnings || [],
        limitations: r.limitations ||
          raw.limitations || [
            'Static road-class speed estimates only; missing OSM hours stay unknown.',
          ],
        geometry: r.geometry || { type: 'LineString', coordinates: [originCoord, destCoord] },
      };
    });

    return {
      schema_version: raw?.schema_version || '1.0.0',
      generated_at: raw?.generated_at || new Date().toISOString(),
      is_mock: Boolean(raw?.is_mock),
      request_id: raw?.request_id || `req_${Date.now()}`,
      origin: originCoord,
      destination: destCoord,
      departure_time: raw?.departure_time || raw?.departure_time_iso || new Date().toISOString(),
      routes,
      warnings: raw?.warnings || [],
    };
  }

  public async getRouteAlternatives(
    req: RouteAlternativesRequest
  ): Promise<RouteAlternativesResponse> {
    if (this.config.qaFlags.simulateNoRoute) {
      return {
        ...MOCK_ROUTE_ALTERNATIVES_RESPONSE,
        generated_at: new Date().toISOString(),
        origin: [req.origin.longitude, req.origin.latitude],
        destination: [req.destination.longitude, req.destination.latitude],
        routes: [],
        warnings: ['No feasible connected road path found between selected points.'],
      };
    }

    if (this.config.qaFlags.simulateApiError) {
      throw new Error('Route computation failed (503 Service Unavailable)');
    }

    const buildMockPayload = (extraWarnings: string[] = []): RouteAlternativesResponse => {
      const staleTs = '2025-01-15T08:00:00+05:30';
      const routes = this.config.qaFlags.simulateStaleData
        ? MOCK_ROUTE_ALTERNATIVES_RESPONSE.routes.map((r) => ({
            ...r,
            source_timestamps: {
              ...r.source_timestamps,
              osm_extract_date: staleTs,
              review_corpus_date: staleTs,
            },
            warnings: [
              'STALE DATA WARNING: Source extracts are older than 30 days.',
              ...r.warnings,
            ],
          }))
        : MOCK_ROUTE_ALTERNATIVES_RESPONSE.routes;

      return {
        ...MOCK_ROUTE_ALTERNATIVES_RESPONSE,
        generated_at: this.config.qaFlags.simulateStaleData
          ? staleTs
          : new Date().toISOString(),
        origin: [req.origin.longitude, req.origin.latitude],
        destination: [req.destination.longitude, req.destination.latitude],
        routes,
        warnings: [...extraWarnings, ...(MOCK_ROUTE_ALTERNATIVES_RESPONSE.warnings || [])],
      };
    };

    if (this.config.isMockMode || this.config.qaFlags.simulateOffline) {
      await new Promise<void>((resolve) => setTimeout(() => resolve(), 180));
      const extra = this.config.qaFlags.simulateOffline
        ? ['Offline mode active: displaying cached Kolkata route alternatives (is_mock: true).']
        : [];
      return buildMockPayload(extra);
    }

    try {
      const backendReq = {
        origin: [req.origin.longitude, req.origin.latitude],
        destination: [req.destination.longitude, req.destination.latitude],
        departure_time: req.departure_time,
      };
      const raw = await this.fetchWithTimeout<any>('/routes/alternatives', {
        method: 'POST',
        body: JSON.stringify(backendReq),
      });
      return this.normalizeRoutesResponse(raw, req);
    } catch (err) {
      return buildMockPayload([
        `Backend unreachable (${(err as Error).message}); serving mock fallback.`,
      ]);
    }
  }

  public async getNearbyPlaces(
    longitude: number,
    latitude: number,
    radiusMeters: number = 1500
  ): Promise<PlacesNearbyResponse> {
    if (this.config.isMockMode || this.config.qaFlags.simulateOffline) {
      return {
        ...MOCK_PLACES_NEARBY_RESPONSE,
        generated_at: new Date().toISOString(),
        center: [longitude, latitude],
        radius_meters: radiusMeters,
      };
    }

    try {
      const raw = await this.fetchWithTimeout<any>(
        `/places/nearby?lon=${longitude}&lat=${latitude}&radius_m=${radiusMeters}`
      );
      const places: AmenityPlace[] = (raw.places || []).map((p: any, idx: number) => ({
        id: p.id || p.poi_id || `poi_${idx}`,
        osm_id: String(p.osm_id || p.poi_id || idx),
        location_id: p.location_id,
        name: p.name || `Unnamed ${p.category || 'Facility'}`,
        category: mapPlaceCategory(p.category),
        location: p.location || p.coordinates || [longitude, latitude],
        distance_meters: Number(p.distance_meters ?? p.distance_m ?? 0),
        opening_hours_raw: p.opening_hours_raw ?? null,
        opening_status: p.opening_status || 'unknown',
        status_evaluated_at: p.status_evaluated_at || raw.evaluated_at_iso,
        address: p.address || 'Kolkata District (OSM)',
        contact_phone: p.contact_phone ?? p.phone ?? null,
        source_dataset: p.source_dataset || 'osm',
        source_date:
          p.source_date || raw.source_timestamps?.pois_extraction_date_utc || '2026-11-25',
      }));

      return {
        schema_version: raw.schema_version || '1.0.0',
        generated_at: raw.generated_at || new Date().toISOString(),
        is_mock: Boolean(raw.is_mock),
        center: raw.center || raw.query?.coordinates || [longitude, latitude],
        radius_meters: raw.radius_meters || raw.query?.radius_m || radiusMeters,
        total_count: raw.total_count ?? raw.count ?? places.length,
        places,
        warnings: raw.warnings || [],
      };
    } catch (err) {
      return {
        ...MOCK_PLACES_NEARBY_RESPONSE,
        generated_at: new Date().toISOString(),
        center: [longitude, latitude],
        warnings: ['Live places service unavailable; showing cached Kolkata OSM POIs.'],
      };
    }
  }

  public async analyseReviews(
    locationId: string = 'kmc_ward_063_park_street',
    coordinates?: [number, number]
  ): Promise<ReviewAnalysisResponse> {
    if (this.config.isMockMode || this.config.qaFlags.simulateOffline) {
      return {
        ...MOCK_REVIEW_ANALYSIS_RESPONSE,
        generated_at: new Date().toISOString(),
        location_id: locationId,
        coordinates: coordinates || MOCK_REVIEW_ANALYSIS_RESPONSE.coordinates,
      };
    }

    const reqBody: ReviewAnalysisRequest = {
      schema_version: '1.0.0',
      location_id: locationId,
      coordinates,
      reviews: [
        {
          review_id: 'live_query_001',
          text: 'Main avenue has active shops, easy metro/bus access, and bright street lighting near the crossing.',
          source_id: 'mobile_client_probe',
          source_date: new Date().toISOString(),
          candidate_aspects: [
            'lighting',
            'commercial_activity',
            'transport_access',
            'general_environment',
          ],
        },
      ],
    };

    try {
      return await this.fetchWithTimeout<ReviewAnalysisResponse>('/reviews/analyse', {
        method: 'POST',
        body: JSON.stringify(reqBody),
      });
    } catch (err) {
      return {
        ...MOCK_REVIEW_ANALYSIS_RESPONSE,
        generated_at: new Date().toISOString(),
        location_id: locationId,
        warnings: ['NLP review service offline; serving contract mock fixture.'],
      };
    }
  }

  public async analyseAudio(payload?: {
    duration_seconds: number;
    sample_rate?: number;
    wavBase64?: string;
  }): Promise<AudioAnalysisResponse> {
    if (this.config.qaFlags.simulateApiError) {
      throw new Error('Audio inference failed (503 Service Unavailable)');
    }

    if (this.config.isMockMode || this.config.qaFlags.simulateOffline) {
      await new Promise<void>((resolve) => setTimeout(() => resolve(), 250));
      return {
        ...MOCK_AUDIO_ANALYSIS_RESPONSE,
        generated_at: new Date().toISOString(),
      };
    }

    try {
      const formData = new FormData();
      formData.append('confidence_threshold', '0.60');
      formData.append('is_mock', 'false');
      formData.append('device_timestamp', new Date().toISOString());
      if (payload?.wavBase64) {
        formData.append('audio_base64', payload.wavBase64);
      }
      return await this.fetchWithTimeout<AudioAnalysisResponse>('/audio/analyse', {
        method: 'POST',
        body: formData,
      });
    } catch (err) {
      return {
        ...MOCK_AUDIO_ANALYSIS_RESPONSE,
        generated_at: new Date().toISOString(),
        warnings: ['Audio service offline; returning mock fixture (is_mock: true).'],
      };
    }
  }

  private async dispatchTwoStepSos(
    req: SosTestRequest,
    mode: 'test' | 'share'
  ): Promise<SosResponse> {
    const recipientObjects = req.recipients.map((phoneOrName, idx) => ({
      name: `Contact ${idx + 1}`,
      channel: 'sms',
      contact: phoneOrName,
    }));

    const preview = await this.fetchWithTimeout<any>('/sos/preview', {
      method: 'POST',
      body: JSON.stringify({
        coordinates: req.origin_coordinates,
        recipients: recipientObjects,
        mode,
        note: req.note,
        trigger_source: 'user_manual',
        auto_triggered: false,
      }),
    });

    const endpoint = mode === 'test' ? '/sos/test' : '/sos/share';
    const confirmed = await this.fetchWithTimeout<any>(endpoint, {
      method: 'POST',
      body: JSON.stringify({
        preview_id: preview.preview_id,
        user_confirmed: true,
        acknowledged_preview: true,
        trigger_source: 'user_manual',
        auto_triggered: false,
      }),
    });

    const rawStatus = confirmed.status;
    const mappedStatus: SosResponse['status'] =
      rawStatus === 'test_sent' || rawStatus === 'test_confirmed'
        ? 'test_confirmed'
        : rawStatus === 'sent' || rawStatus === 'cancelled' || rawStatus === 'failed'
          ? rawStatus
          : mode === 'test'
            ? 'test_confirmed'
            : 'sent';

    return {
      schema_version: confirmed.schema_version || '1.0.0',
      generated_at: confirmed.generated_at || new Date().toISOString(),
      is_mock: Boolean(confirmed.is_mock),
      request_id: confirmed.request_id || confirmed.preview_id || 'sos_confirmed',
      status: mappedStatus,
      timestamp:
        confirmed.timestamp || confirmed.dispatched_at_iso || new Date().toISOString(),
      recipients_notified: Array.isArray(confirmed.recipients_notified)
        ? confirmed.recipients_notified
        : req.recipients,
      message:
        confirmed.message ||
        (mode === 'test'
          ? '[TEST DEMO] SOS test confirmed by backend.'
          : 'SOS share confirmed by backend.'),
      warnings: confirmed.warnings,
    };
  }

  public async triggerSosTest(req: SosTestRequest): Promise<SosResponse> {
    if (this.config.qaFlags.simulateApiError) {
      return {
        schema_version: '1.0.0',
        generated_at: new Date().toISOString(),
        is_mock: true,
        request_id: 'sos_test_failed',
        status: 'failed',
        timestamp: new Date().toISOString(),
        recipients_notified: [],
        message: 'SOS test gateway returned error (simulated). Never assume sent without confirmation.',
      };
    }

    if (this.config.isMockMode || this.config.qaFlags.simulateOffline) {
      await new Promise<void>((resolve) => setTimeout(() => resolve(), 200));
      return {
        ...MOCK_SOS_TEST_RESPONSE,
        generated_at: new Date().toISOString(),
        timestamp: new Date().toISOString(),
      };
    }

    try {
      return await this.dispatchTwoStepSos(req, 'test');
    } catch (err) {
      return {
        schema_version: '1.0.0',
        generated_at: new Date().toISOString(),
        is_mock: false,
        request_id: 'sos_failed_offline',
        status: 'failed',
        timestamp: new Date().toISOString(),
        recipients_notified: [],
        message: `Failed to reach backend SOS test endpoint: ${(err as Error).message}`,
      };
    }
  }

  public async shareSos(req: SosTestRequest): Promise<SosResponse> {
    if (this.config.isMockMode) {
      return this.triggerSosTest(req);
    }

    try {
      return await this.dispatchTwoStepSos(req, 'share');
    } catch (err) {
      return {
        schema_version: '1.0.0',
        generated_at: new Date().toISOString(),
        is_mock: false,
        request_id: 'sos_real_failed',
        status: 'failed',
        timestamp: new Date().toISOString(),
        recipients_notified: [],
        message: `SOS transmission failed — NOT sent: ${(err as Error).message}`,
      };
    }
  }
}

export const apiClient = new PathPilotApiClient();
