import React, { createContext, useContext, useState, useEffect } from 'react';
import { Coordinate, AmenityPlace } from '../types/api';
import { RouteState } from '../types/route';
import { apiClient, QaSimulationFlags } from '../services/apiClient';
import { locationService } from '../services/locationService';
import { audioService } from '../services/audioService';
import { KOLKATA_LANDMARKS } from '../services/mockData';

interface AppContextType {
  routeState: RouteState;
  setOrigin: (name: string, coordinate: Coordinate, isManual?: boolean) => void;
  setDestination: (name: string, coordinate: Coordinate) => void;
  fetchRouteAlternatives: () => Promise<void>;
  selectRoute: (routeId: string) => void;
  startJourney: (routeId: string) => void;
  stopJourney: () => void;

  nearbyPlaces: AmenityPlace[];
  isLoadingPlaces: boolean;
  refreshNearbyPlaces: () => Promise<void>;

  isMockMode: boolean;
  setMockMode: (val: boolean) => void;
  backendUrl: string;
  setBackendUrl: (url: string) => void;

  hasLocationPermission: boolean;
  gpsProviderOff: boolean;
  requestLocationPermission: () => Promise<boolean>;
  refreshCurrentGpsOrigin: () => Promise<void>;

  qaFlags: QaSimulationFlags & {
    simulateGpsOff: boolean;
    simulateLocationDenied: boolean;
    simulateMicDenied: boolean;
  };
  toggleQaFlag: (
    flag:
      | keyof QaSimulationFlags
      | 'simulateGpsOff'
      | 'simulateLocationDenied'
      | 'simulateMicDenied',
    value: boolean
  ) => void;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [routeState, setRouteState] = useState<RouteState>({
    routes: [],
    selectedRouteId: null,
    activeJourneyRouteId: null,
    isLoading: false,
    error: null,
    lastUpdated: null,
    isStale: false,
    isMockData: true,
    fallbackReason: null,
    origin: {
      name: KOLKATA_LANDMARKS[0].name,
      coordinate: KOLKATA_LANDMARKS[0].coordinate,
      isManual: false,
    },
    destination: {
      name: KOLKATA_LANDMARKS[4].name,
      coordinate: KOLKATA_LANDMARKS[4].coordinate,
    },
  });

  const [nearbyPlaces, setNearbyPlaces] = useState<AmenityPlace[]>([]);
  const [isLoadingPlaces, setIsLoadingPlaces] = useState<boolean>(false);
  const [isMockMode, setIsMockModeState] = useState<boolean>(true);
  const [backendUrl, setBackendUrlState] = useState<string>('http://localhost:8000/api/v1');
  const [hasLocationPermission, setHasLocationPermission] = useState<boolean>(true);
  const [gpsProviderOff, setGpsProviderOff] = useState<boolean>(false);

  const [qaFlags, setQaFlags] = useState({
    simulateOffline: false,
    simulateApiError: false,
    simulateNoRoute: false,
    simulateStaleData: false,
    simulateGpsOff: false,
    simulateLocationDenied: false,
    simulateMicDenied: false,
  });

  const setMockMode = (val: boolean) => {
    setIsMockModeState(val);
    apiClient.setMockMode(val);
    void fetchRouteAlternatives();
    void refreshNearbyPlaces();
  };

  const setBackendUrl = (url: string) => {
    setBackendUrlState(url);
    apiClient.updateConfig({ baseUrl: url });
  };

  const toggleQaFlag = (
    flag:
      | keyof QaSimulationFlags
      | 'simulateGpsOff'
      | 'simulateLocationDenied'
      | 'simulateMicDenied',
    value: boolean
  ) => {
    setQaFlags((prev) => ({ ...prev, [flag]: value }));
    if (flag === 'simulateGpsOff') {
      locationService.setSimulateGpsOff(value);
      setGpsProviderOff(value);
    } else if (flag === 'simulateLocationDenied') {
      locationService.setSimulatePermissionDenied(value);
      setHasLocationPermission(!value);
    } else if (flag === 'simulateMicDenied') {
      audioService.setSimulateMicDenied(value);
    } else {
      apiClient.setQaFlag(flag, value);
    }
  };

  const setOrigin = (name: string, coordinate: Coordinate, isManual: boolean = true) => {
    setRouteState((prev) => ({
      ...prev,
      origin: { name, coordinate, isManual },
    }));
    if (isManual) {
      locationService.setManualOrigin(name, coordinate);
    } else {
      locationService.clearManualOrigin();
    }
  };

  const setDestination = (name: string, coordinate: Coordinate) => {
    setRouteState((prev) => ({
      ...prev,
      destination: { name, coordinate },
    }));
  };

  const selectRoute = (routeId: string) => {
    setRouteState((prev) => ({ ...prev, selectedRouteId: routeId }));
  };

  const startJourney = (routeId: string) => {
    setRouteState((prev) => ({
      ...prev,
      selectedRouteId: routeId,
      activeJourneyRouteId: routeId,
    }));
  };

  const stopJourney = () => {
    setRouteState((prev) => ({
      ...prev,
      activeJourneyRouteId: null,
    }));
  };

  const fetchRouteAlternatives = async () => {
    if (!routeState.origin || !routeState.destination) {
      setRouteState((prev) => ({ ...prev, error: 'Origin and destination must be set.' }));
      return;
    }

    setRouteState((prev) => ({ ...prev, isLoading: true, error: null }));

    try {
      const response = await apiClient.getRouteAlternatives({
        origin: {
          latitude: routeState.origin.coordinate[1],
          longitude: routeState.origin.coordinate[0],
          name: routeState.origin.name,
        },
        destination: {
          latitude: routeState.destination.coordinate[1],
          longitude: routeState.destination.coordinate[0],
          name: routeState.destination.name,
        },
      });

      const genDate = Date.parse(response.generated_at);
      const isStale =
        qaFlags.simulateStaleData ||
        (!Number.isNaN(genDate) && Date.now() - genDate > 1000 * 60 * 60 * 24 * 14);

      const responseIsMock = Boolean(response.is_mock);
      const fallbackReason =
        responseIsMock && response.warnings && response.warnings.length > 0
          ? response.warnings[0]
          : null;

      if (!response.routes || response.routes.length === 0) {
        setRouteState((prev) => ({
          ...prev,
          routes: [],
          selectedRouteId: null,
          isLoading: false,
          error:
            response.warnings?.[0] ||
            'No feasible distinct routes found for this origin and destination.',
          lastUpdated: response.generated_at,
          isStale,
          isMockData: responseIsMock,
          fallbackReason,
        }));
        return;
      }

      setRouteState((prev) => ({
        ...prev,
        routes: response.routes,
        selectedRouteId: response.routes[0].id,
        isLoading: false,
        error: null,
        lastUpdated: response.generated_at,
        isStale,
        isMockData: responseIsMock,
        fallbackReason,
      }));
    } catch (err) {
      setRouteState((prev) => ({
        ...prev,
        isLoading: false,
        error: `Unable to calculate routes: ${(err as Error).message}`,
      }));
    }
  };

  const refreshNearbyPlaces = async () => {
    setIsLoadingPlaces(true);
    try {
      const coord = routeState.origin?.coordinate || KOLKATA_LANDMARKS[0].coordinate;
      const res = await apiClient.getNearbyPlaces(coord[0], coord[1], 2000);
      setNearbyPlaces(res.places || []);
    } catch {
      // Handled by apiClient fallback
    } finally {
      setIsLoadingPlaces(false);
    }
  };

  const requestLocationPermission = async (): Promise<boolean> => {
    const res = await locationService.requestLocationPermission();
    setHasLocationPermission(res.granted);
    return res.granted;
  };

  const refreshCurrentGpsOrigin = async () => {
    const loc = await locationService.getCurrentLocation();
    setGpsProviderOff(Boolean(loc.gpsProviderOff));
    setRouteState((prev) => ({
      ...prev,
      origin: {
        name: loc.locationName,
        coordinate: loc.coordinate,
        isManual: loc.isManualFallback,
      },
    }));
  };

  useEffect(() => {
    fetchRouteAlternatives();
    refreshNearbyPlaces();
  }, []);

  return (
    <AppContext.Provider
      value={{
        routeState,
        setOrigin,
        setDestination,
        fetchRouteAlternatives,
        selectRoute,
        startJourney,
        stopJourney,
        nearbyPlaces,
        isLoadingPlaces,
        refreshNearbyPlaces,
        isMockMode,
        setMockMode,
        backendUrl,
        setBackendUrl,
        hasLocationPermission,
        gpsProviderOff,
        requestLocationPermission,
        refreshCurrentGpsOrigin,
        qaFlags,
        toggleQaFlag,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
};
