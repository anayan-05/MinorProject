import { Coordinate, RouteItem } from './api';

export interface RouteState {
  routes: RouteItem[];
  selectedRouteId: string | null;
  activeJourneyRouteId: string | null;
  isLoading: boolean;
  error: string | null;
  lastUpdated: string | null;
  isStale: boolean;
  isMockData: boolean;
  fallbackReason: string | null;
  origin: {
    name: string;
    coordinate: Coordinate;
    isManual: boolean;
  } | null;
  destination: {
    name: string;
    coordinate: Coordinate;
  } | null;
}

export interface RouteDetailParams {
  routeId: string;
}
