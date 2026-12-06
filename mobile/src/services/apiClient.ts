import {
  HealthResponse,
  RouteAlternativesRequest,
  RouteAlternativesResponse,
  PlacesNearbyResponse,
  ReviewAnalysisRequest,
  ReviewAnalysisResponse,
  AudioAnalysisResponse,
  SosTestRequest,
  SosResponse,
} from '../types/api';
import {
  MOCK_ROUTE_ALTERNATIVES_RESPONSE,
  MOCK_PLACES_NEARBY_RESPONSE,
  MOCK_REVIEW_ANALYSIS_RESPONSE,
  MOCK_AUDIO_ANALYSIS_RESPONSE,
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
  timeoutMs: 6000,
  qaFlags: {
    simulateOffline: false,
    simulateApiError: false,
    simulateNoRoute: false,
    simulateStaleData: false,
  },
};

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

    return await this.fetchWithTimeout<HealthResponse>('/health');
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
      return await this.fetchWithTimeout<RouteAlternativesResponse>('/routes/alternatives', {
        method: 'POST',
        body: JSON.stringify(req),
      });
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
      return await this.fetchWithTimeout<PlacesNearbyResponse>(
        `/places/nearby?lon=${longitude}&lat=${latitude}&radius=${radiusMeters}`
      );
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
          text: 'Main avenue has active shops and bright street lighting near the crossing.',
          source_id: 'mobile_client_probe',
          source_date: new Date().toISOString(),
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
      return await this.fetchWithTimeout<SosResponse>('/sos/test', {
        method: 'POST',
        body: JSON.stringify(req),
      });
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
      return await this.fetchWithTimeout<SosResponse>('/sos/share', {
        method: 'POST',
        body: JSON.stringify(req),
      });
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
