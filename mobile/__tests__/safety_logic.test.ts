import { sosService } from '../src/services/sosService';
import { audioService } from '../src/services/audioService';
import { locationService } from '../src/services/locationService';
import { apiClient } from '../src/services/apiClient';

describe('Safety Workflow & QA Edge Cases', () => {
  beforeEach(() => {
    apiClient.updateConfig({
      isMockMode: true,
      qaFlags: {
        simulateOffline: false,
        simulateApiError: false,
        simulateNoRoute: false,
        simulateStaleData: false,
      },
    });
    locationService.setSimulateGpsOff(false);
    locationService.setSimulatePermissionDenied(false);
    locationService.clearManualOrigin();
    audioService.setSimulateMicDenied(false);
  });

  test('SOS test mode labels payload [TEST DEMO] and never claims live dispatch', async () => {
    const preview = sosService.buildPreview([88.3516, 22.5535], 'Park Street', true);
    expect(preview.testMode).toBe(true);
    expect(preview.messageText).toContain('[TEST DEMO]');

    const res = await sosService.executeSos(preview);
    expect(res.status).toBe('test_confirmed');
    expect(res.is_mock).toBe(true);
  });

  test('Audio capture requires explicit consent and rejects mic denial', async () => {
    audioService.setConsent(false);
    await expect(audioService.startRecording()).rejects.toThrow(
      'User consent must be explicitly granted before starting audio capture.'
    );

    audioService.setConsent(true);
    audioService.setSimulateMicDenied(true);
    await expect(audioService.startRecording()).rejects.toThrow(
      'Microphone permission denied. Audio monitoring remains disabled.'
    );
  });

  test('Location service handles permission denial, GPS off, and manual origin fallback', async () => {
    locationService.setSimulatePermissionDenied(true);
    const perm = await locationService.requestLocationPermission();
    expect(perm.granted).toBe(false);

    const locDenied = await locationService.getCurrentLocation();
    expect(locDenied.isManualFallback).toBe(true);

    locationService.setSimulatePermissionDenied(false);
    locationService.setSimulateGpsOff(true);
    const locGpsOff = await locationService.getCurrentLocation();
    expect(locGpsOff.isManualFallback).toBe(true);
    expect(locGpsOff.gpsProviderOff).toBe(true);

    locationService.setManualOrigin('Esplanade Hub', [88.3516, 22.5645]);
    const locManual = await locationService.getCurrentLocation();
    expect(locManual.isManualFallback).toBe(true);
    expect(locManual.coordinate).toEqual([88.3516, 22.5645]);
  });

  test('API client handles no route, API failure, offline fallback, and stale data', async () => {
    const req = {
      origin: { latitude: 22.5535, longitude: 88.3516 },
      destination: { latitude: 22.5769, longitude: 88.4326 },
    };

    apiClient.setQaFlag('simulateNoRoute', true);
    const noRouteRes = await apiClient.getRouteAlternatives(req);
    expect(noRouteRes.routes).toHaveLength(0);

    apiClient.setQaFlag('simulateNoRoute', false);
    apiClient.setQaFlag('simulateApiError', true);
    await expect(apiClient.getRouteAlternatives(req)).rejects.toThrow('503 Service Unavailable');

    apiClient.setQaFlag('simulateApiError', false);
    apiClient.setQaFlag('simulateStaleData', true);
    const staleRes = await apiClient.getRouteAlternatives(req);
    expect(staleRes.routes[0].warnings[0]).toContain('STALE DATA WARNING');

    apiClient.setQaFlag('simulateStaleData', false);
    apiClient.setQaFlag('simulateOffline', true);
    const offlineRes = await apiClient.getRouteAlternatives(req);
    expect(offlineRes.is_mock).toBe(true);
    expect(offlineRes.warnings?.[0]).toContain('Offline mode active');
  });
});
