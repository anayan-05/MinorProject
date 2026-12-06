import { NavigatorScreenParams } from '@react-navigation/native';

export type RootStackParamList = {
  OnboardingPermissions: undefined;
  MainTabs: NavigatorScreenParams<MainTabParamList> | undefined;
  DestinationSearch: undefined;
  RouteAlternatives: undefined;
  RouteDetailEvidence: { routeId: string };
  ReviewInsights: { locationId?: string; areaName?: string };
  AudioConsentCapture: undefined;
  SosPreviewConfirm: undefined;
  EmergencyResources: undefined;
  PrivacySettings: undefined;
};

export type MainTabParamList = {
  HomeMap: undefined;
  RoutesTab: undefined;
  EmergencyTab: undefined;
  SettingsTab: undefined;
};
