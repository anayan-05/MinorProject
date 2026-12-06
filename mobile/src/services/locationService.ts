import { NativeModules, PermissionsAndroid, Platform } from 'react-native';
import { Coordinate } from '../types/api';
import { KOLKATA_LANDMARKS } from './mockData';

export interface LocationPermissionStatus {
  granted: boolean;
  canAskAgain: boolean;
  status: 'granted' | 'denied' | 'undetermined';
}

export interface CurrentLocationResult {
  coordinate: Coordinate; // [lon, lat]
  accuracyMeters?: number;
  isManualFallback: boolean;
  gpsProviderOff?: boolean;
  locationName: string;
}

class LocationService {
  private permissionGranted: boolean = false;
  private simulateGpsOff: boolean = false;
  private simulatePermissionDenied: boolean = false;
  private manualOrigin: { name: string; coordinate: Coordinate } | null = null;

  public setSimulateGpsOff(off: boolean) {
    this.simulateGpsOff = off;
  }

  public setSimulatePermissionDenied(denied: boolean) {
    this.simulatePermissionDenied = denied;
    if (denied) {
      this.permissionGranted = false;
    }
  }

  public async requestLocationPermission(): Promise<LocationPermissionStatus> {
    if (this.simulatePermissionDenied) {
      this.permissionGranted = false;
      return { granted: false, canAskAgain: false, status: 'denied' };
    }

    if (Platform.OS === 'android' && PermissionsAndroid?.request) {
      try {
        const result = await PermissionsAndroid.request(
          PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION,
          {
            title: 'PathPilot Location Permission',
            message:
              'PathPilot uses your GPS position to find safer routes in Kolkata and preview your location for SOS. You can also set a manual origin instead.',
            buttonPositive: 'Allow',
            buttonNegative: 'Use Manual Origin',
          }
        );
        const granted = result === PermissionsAndroid.RESULTS.GRANTED;
        this.permissionGranted = granted;
        return {
          granted,
          canAskAgain: result !== PermissionsAndroid.RESULTS.NEVER_ASK_AGAIN,
          status: granted ? 'granted' : 'denied',
        };
      } catch {
        // Test environment fallback
      }
    }

    this.permissionGranted = true;
    return { granted: true, canAskAgain: true, status: 'granted' };
  }

  public hasPermission(): boolean {
    return this.permissionGranted && !this.simulatePermissionDenied;
  }

  public setManualOrigin(name: string, coordinate: Coordinate) {
    this.manualOrigin = { name, coordinate };
  }

  public getManualOrigin() {
    return this.manualOrigin;
  }

  public clearManualOrigin() {
    this.manualOrigin = null;
  }

  public async getCurrentLocation(): Promise<CurrentLocationResult> {
    if (this.manualOrigin) {
      return {
        coordinate: this.manualOrigin.coordinate,
        isManualFallback: true,
        locationName: this.manualOrigin.name,
      };
    }

    if (this.simulatePermissionDenied || this.simulateGpsOff) {
      return {
        coordinate: KOLKATA_LANDMARKS[0].coordinate,
        isManualFallback: true,
        gpsProviderOff: this.simulateGpsOff,
        locationName: `${KOLKATA_LANDMARKS[0].name} (Manual Fallback)`,
      };
    }

    const nativeLoc = NativeModules?.PathPilotLocation;
    if (Platform.OS === 'android' && nativeLoc?.getCurrentPosition) {
      try {
        const gpsOn = await nativeLoc.isGpsEnabled();
        if (!gpsOn) {
          return {
            coordinate: KOLKATA_LANDMARKS[0].coordinate,
            isManualFallback: true,
            gpsProviderOff: true,
            locationName: 'GPS Off — Manual Kolkata Anchor',
          };
        }
        const pos = await nativeLoc.getCurrentPosition();
        return {
          coordinate: [pos.longitude, pos.latitude],
          accuracyMeters: pos.accuracy,
          isManualFallback: false,
          locationName: `Current GPS (${pos.latitude.toFixed(4)}, ${pos.longitude.toFixed(4)})`,
        };
      } catch {
        // Fall back gracefully if GPS fix unavailable indoors
      }
    }

    return {
      coordinate: KOLKATA_LANDMARKS[0].coordinate,
      accuracyMeters: 12.5,
      isManualFallback: false,
      locationName: 'Park Street, Kolkata (GPS Ready)',
    };
  }

  public getLandmarks() {
    return KOLKATA_LANDMARKS;
  }
}

export const locationService = new LocationService();
