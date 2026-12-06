import React from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  SafeAreaView,
  StatusBar,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { MapViewSpike } from '../components/MapViewSpike';
import { MockBanner } from '../components/MockBanner';
import { SafetyScoreBadge } from '../components/SafetyScoreBadge';
import {
  BellIcon,
  LocationPinIcon,
  MicIcon,
  RouteIcon,
  SearchIcon,
  SettingsIcon,
  ShieldAlertIcon,
  ShieldIcon,
  UsersIcon,
} from '../components/AppIcons';
import { sosService } from '../services/sosService';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;

export const HomeScreen: React.FC = () => {
  const navigation = useNavigation<NavigationProp>();
  const {
    routeState,
    selectRoute,
    startJourney,
    stopJourney,
    isMockMode,
    nearbyPlaces,
    hasLocationPermission,
    gpsProviderOff,
    refreshCurrentGpsOrigin,
    qaFlags,
  } = useApp();

  const selectedRoute =
    routeState.routes.find((r) => r.id === routeState.selectedRouteId) ||
    routeState.routes[0];
  const activeJourney = routeState.routes.find(
    (r) => r.id === routeState.activeJourneyRouteId
  );
  const contacts = sosService.getEmergencyContacts();
  const showMockBanner = isMockMode || routeState.isMockData;
  const mockBannerMessage =
    !isMockMode && routeState.isMockData && routeState.fallbackReason
      ? `LIVE BACKEND FALLBACK • ${routeState.fallbackReason}`
      : undefined;

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar barStyle="dark-content" backgroundColor={colors.background} />
      <MockBanner
        isMock={showMockBanner}
        isOffline={qaFlags.simulateOffline}
        isStale={routeState.isStale}
        message={mockBannerMessage}
      />

      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        {/* Top Greeting Header matching reference mockups */}
        <View style={styles.headerRow}>
          <View style={styles.headerLeft}>
            <View style={styles.locationRow}>
              <LocationPinIcon size={13} color={colors.teal} />
              <Text style={styles.locationSub} numberOfLines={1}>
                {!hasLocationPermission
                  ? 'Manual Origin Mode (GPS Denied)'
                  : gpsProviderOff
                  ? 'GPS Off — Fallback Anchor'
                  : routeState.origin?.name || 'Kolkata, West Bengal'}
              </Text>
            </View>
            <Text style={styles.greetingTitle}>Hello, Traveller</Text>
          </View>
          <View style={styles.headerRight}>
            <TouchableOpacity
              style={styles.iconCircle}
              onPress={() => navigation.navigate('EmergencyResources')}
              accessibilityLabel="Emergency alerts and helplines"
            >
              <BellIcon size={18} color={colors.navy} />
            </TouchableOpacity>
            <TouchableOpacity
              style={styles.iconCircle}
              onPress={() => navigation.navigate('PrivacySettings')}
              accessibilityLabel="Settings and QA checks"
            >
              <SettingsIcon size={18} color={colors.navy} />
            </TouchableOpacity>
          </View>
        </View>

        {/* Active Journey Live Card */}
        {activeJourney && (
          <View style={styles.activeJourneyCard}>
            <View style={styles.activeTopRow}>
              <View style={styles.livePill}>
                <View style={styles.liveDot} />
                <Text style={styles.livePillText}>Active Monitoring</Text>
              </View>
              <TouchableOpacity style={styles.stopJourneyBtn} onPress={stopJourney}>
                <Text style={styles.stopJourneyText}>End</Text>
              </TouchableOpacity>
            </View>
            <Text style={styles.activeDestTitle}>
              On the way to {routeState.destination?.name}
            </Text>
            <View style={styles.activeMetricsRow}>
              <View style={styles.pastelTileBlue}>
                <Text style={styles.tileLabel}>ETA</Text>
                <Text style={styles.tileValBlue}>
                  {Math.round(activeJourney.duration_seconds / 60)} mins
                </Text>
              </View>
              <View style={styles.pastelTileMint}>
                <Text style={styles.tileLabel}>REMAINING</Text>
                <Text style={styles.tileValMint}>
                  {(activeJourney.distance_meters / 1000).toFixed(1)} km
                </Text>
              </View>
              <View style={styles.pastelTilePeach}>
                <Text style={styles.tileLabel}>COVERAGE</Text>
                <Text style={styles.tileValPeach}>
                  {Math.round(activeJourney.evidence_coverage * 100)}%
                </Text>
              </View>
            </View>
            <TouchableOpacity
              style={styles.shareStatusBtn}
              onPress={() => navigation.navigate('SosPreviewConfirm')}
            >
              <Text style={styles.shareStatusText}>Share Live Status / SOS Preview</Text>
            </TouchableOpacity>
          </View>
        )}

        {/* Search Pill with Audio Guardian Circle */}
        <View style={styles.searchRow}>
          <TouchableOpacity
            style={styles.searchPill}
            onPress={() => navigation.navigate('DestinationSearch')}
            activeOpacity={0.85}
          >
            <View style={styles.searchIconWrap}>
              <SearchIcon size={18} color={colors.textSecondary} />
            </View>
            <View style={styles.searchTextWrap}>
              <Text style={styles.searchPlaceholder} numberOfLines={1}>
                {routeState.destination?.name
                  ? `To: ${routeState.destination.name}`
                  : 'Where are you heading?'}
              </Text>
              <Text style={styles.searchSub} numberOfLines={1}>
                From: {routeState.origin?.name || 'Tap to set origin'}
              </Text>
            </View>
          </TouchableOpacity>

          <TouchableOpacity
            style={styles.micCircle}
            onPress={() => navigation.navigate('AudioConsentCapture')}
            accessibilityLabel="Open Audio Guardian"
          >
            <MicIcon size={20} color={colors.navy} />
          </TouchableOpacity>
        </View>

        {/* Horizontal Filter / Quick Mode Chips matching reference carousel UI */}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.chipRow}
        >
          <TouchableOpacity
            style={[styles.filterChip, styles.filterChipGold]}
            onPress={() => navigation.navigate('RouteAlternatives')}
          >
            <RouteIcon size={14} color={colors.navy} />
            <Text style={styles.filterChipTextDark}>Safe Routes</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.filterChip}
            onPress={() =>
              navigation.navigate('ReviewInsights', {
                locationId: 'kmc_ward_063_park_street',
                areaName: routeState.destination?.name || 'Park Street Corridor',
              })
            }
          >
            <Text style={styles.filterChipText}>Review NLP</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.filterChip}
            onPress={() => navigation.navigate('AudioConsentCapture')}
          >
            <Text style={styles.filterChipText}>Audio Check</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.filterChip}
            onPress={() => navigation.navigate('EmergencyResources')}
          >
            <Text style={styles.filterChipText}>1091 • 112</Text>
          </TouchableOpacity>
        </ScrollView>

        {/* Hero SOS Button with Soft Multi-Ring Halo */}
        <View style={styles.sosHeroSection}>
          <View style={styles.sosHaloOuter}>
            <View style={styles.sosHaloInner}>
              <TouchableOpacity
                style={styles.sosCircle}
                onPress={() => navigation.navigate('SosPreviewConfirm')}
                activeOpacity={0.85}
                accessibilityLabel="Open SOS preview and confirmation"
              >
                <ShieldAlertIcon size={26} color="#FFFFFF" />
                <Text style={styles.sosMainLabel}>SOS</Text>
              </TouchableOpacity>
            </View>
          </View>
          <Text style={styles.sosCaption}>TAP FOR SOS PREVIEW & CONFIRM</Text>
        </View>

        {/* 2x2 Quick Action Cards */}
        <View style={styles.gridRow}>
          <TouchableOpacity
            style={[styles.quickTile, { backgroundColor: colors.pastelBlue }]}
            onPress={() => navigation.navigate('RouteAlternatives')}
          >
            <View style={[styles.tileBadgeIcon, { backgroundColor: '#FFFFFF' }]}>
              <RouteIcon size={17} color={colors.pastelBlueText} />
            </View>
            <Text style={[styles.quickTitle, { color: colors.navy }]}>Safe Routes</Text>
            <Text style={styles.quickSub}>Compare up to 3 paths</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.quickTile, { backgroundColor: colors.pastelPeach }]}
            onPress={() => navigation.navigate('AudioConsentCapture')}
          >
            <View style={[styles.tileBadgeIcon, { backgroundColor: '#FFFFFF' }]}>
              <MicIcon size={17} color={colors.pastelPeachText} />
            </View>
            <Text style={[styles.quickTitle, { color: colors.navy }]}>Audio Guardian</Text>
            <Text style={styles.quickSub}>User-started cue check</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.gridRow}>
          <TouchableOpacity
            style={[styles.quickTile, { backgroundColor: colors.pastelMint }]}
            onPress={() =>
              navigation.navigate('ReviewInsights', {
                locationId: 'kmc_ward_063_park_street',
                areaName: 'Park Street Corridor',
              })
            }
          >
            <View style={[styles.tileBadgeIcon, { backgroundColor: '#FFFFFF' }]}>
              <LocationPinIcon size={17} color={colors.pastelMintText} />
            </View>
            <Text style={[styles.quickTitle, { color: colors.navy }]}>Review Insights</Text>
            <Text style={styles.quickSub}>Kolkata ABSA perceptions</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.quickTile, { backgroundColor: colors.surface }]}
            onPress={() => navigation.navigate('EmergencyResources')}
          >
            <View style={[styles.tileBadgeIcon, { backgroundColor: colors.pastelBlue }]}>
              <ShieldIcon size={17} color={colors.navy} />
            </View>
            <Text style={[styles.quickTitle, { color: colors.navy }]}>Emergency Help</Text>
            <Text style={styles.quickSub}>1091 • 112 • Verified POIs</Text>
          </TouchableOpacity>
        </View>

        {/* Deep Navy Trusted Contacts Banner */}
        <TouchableOpacity
          style={styles.navyBanner}
          onPress={() => navigation.navigate('EmergencyResources')}
          activeOpacity={0.9}
        >
          <View style={styles.navyBannerLeft}>
            <View style={styles.navyIconWell}>
              <UsersIcon size={20} color="#FFFFFF" />
            </View>
            <View>
              <Text style={styles.navyBannerTitle}>Trusted Contacts</Text>
              <Text style={styles.navyBannerSub}>
                {contacts.length} configured guardians • Verified 24/7 helplines
              </Text>
            </View>
          </View>
          <Text style={styles.navyBannerArrow}>›</Text>
        </TouchableOpacity>

        {/* Interactive Map Preview & Selected Route Card */}
        <View style={styles.sectionHeaderRow}>
          <Text style={styles.sectionTitle}>Corridor Map & Route Preview</Text>
          <TouchableOpacity onPress={() => navigation.navigate('RouteAlternatives')}>
            <Text style={styles.seeAllText}>See All</Text>
          </TouchableOpacity>
        </View>

        <MapViewSpike
          origin={routeState.origin?.coordinate || [88.3516, 22.5535]}
          destination={routeState.destination?.coordinate || [88.4326, 22.5769]}
          originName={routeState.origin?.name}
          destinationName={routeState.destination?.name}
          routes={routeState.routes}
          selectedRouteId={routeState.selectedRouteId}
          nearbyPlaces={nearbyPlaces}
          onSelectRoute={selectRoute}
          onRecenter={refreshCurrentGpsOrigin}
          height={200}
        />

        {routeState.isLoading ? (
          <View style={styles.routeSummaryCard}>
            <Text style={styles.routeProfileLabel}>CALCULATING ROUTES</Text>
            <Text style={styles.routeStatsLine}>
              Evaluating Kolkata OSM road network & safety evidence on local backend...
            </Text>
          </View>
        ) : routeState.error && routeState.routes.length === 0 ? (
          <View style={styles.errorCard}>
            <Text style={styles.errorTitle}>No Route Available</Text>
            <Text style={styles.errorText}>{routeState.error}</Text>
          </View>
        ) : (
          selectedRoute && (
            <View style={styles.routeSummaryCard}>
              <TouchableOpacity
                onPress={() =>
                  navigation.navigate('RouteDetailEvidence', { routeId: selectedRoute.id })
                }
              >
                <View style={styles.routeCardTop}>
                  <View style={{ flex: 1, marginRight: 8 }}>
                    <Text style={styles.routeProfileLabel}>
                      {selectedRoute.profile === 'safest'
                        ? 'SAFEST ESTIMATED'
                        : selectedRoute.profile.toUpperCase()}
                    </Text>
                    <Text style={styles.routeName}>{selectedRoute.name}</Text>
                  </View>
                  <SafetyScoreBadge
                    score={selectedRoute.estimated_safety_score}
                    interpretation={selectedRoute.interpretation}
                    profile={selectedRoute.profile}
                  />
                </View>
                <Text style={styles.routeStatsLine}>
                  {Math.round(selectedRoute.duration_seconds / 60)} min •{' '}
                  {(selectedRoute.distance_meters / 1000).toFixed(1)} km •{' '}
                  {selectedRoute.amenity_summary.open_count} reported open •{' '}
                  {selectedRoute.amenity_summary.unknown_count} unknown hours
                </Text>
              </TouchableOpacity>
              <View style={styles.homeRouteActionRow}>
                <TouchableOpacity
                  style={styles.homeEvidenceBtn}
                  onPress={() =>
                    navigation.navigate('RouteDetailEvidence', { routeId: selectedRoute.id })
                  }
                >
                  <Text style={styles.homeEvidenceBtnText}>Evidence</Text>
                </TouchableOpacity>
                <TouchableOpacity
                  style={styles.homeStartBtn}
                  onPress={() => startJourney(selectedRoute.id)}
                >
                  <Text style={styles.homeStartBtnText}>
                    {activeJourney?.id === selectedRoute.id ? 'Journey Active' : 'Start Journey'}
                  </Text>
                </TouchableOpacity>
              </View>
            </View>
          )
        )}
      </ScrollView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background,
  },
  scrollContent: {
    padding: spacing.lg,
    paddingBottom: 100,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  headerLeft: {
    flex: 1,
    marginRight: spacing.sm,
  },
  locationRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  locationSub: {
    ...typography.caption,
    color: colors.textSecondary,
    fontWeight: '600',
    flexShrink: 1,
  },
  greetingTitle: {
    ...typography.hero,
    color: colors.navy,
    marginTop: 2,
  },
  headerRight: {
    flexDirection: 'row',
    gap: 8,
  },
  iconCircle: {
    width: 42,
    height: 42,
    borderRadius: 21,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 4,
    elevation: 2,
  },
  activeJourneyCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.teal,
    marginBottom: spacing.md,
    shadowColor: colors.teal,
    shadowOpacity: 0.12,
    shadowRadius: 8,
    elevation: 4,
  },
  activeTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.xs,
  },
  livePill: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.tealLight,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
    gap: 6,
  },
  liveDot: {
    width: 7,
    height: 7,
    borderRadius: 4,
    backgroundColor: colors.tealDark,
  },
  livePillText: {
    ...typography.badge,
    color: colors.tealDark,
  },
  stopJourneyBtn: {
    backgroundColor: colors.safetyLowBg,
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
  },
  stopJourneyText: {
    ...typography.badge,
    color: colors.safetyLow,
  },
  activeDestTitle: {
    ...typography.h3,
    color: colors.navy,
    marginBottom: spacing.sm,
  },
  activeMetricsRow: {
    flexDirection: 'row',
    gap: 8,
    marginBottom: spacing.sm,
  },
  pastelTileBlue: {
    flex: 1,
    backgroundColor: colors.pastelBlue,
    borderRadius: spacing.radiusMd,
    padding: spacing.sm,
  },
  pastelTileMint: {
    flex: 1,
    backgroundColor: colors.pastelMint,
    borderRadius: spacing.radiusMd,
    padding: spacing.sm,
  },
  pastelTilePeach: {
    flex: 1,
    backgroundColor: colors.pastelPeach,
    borderRadius: spacing.radiusMd,
    padding: spacing.sm,
  },
  tileLabel: {
    ...typography.badge,
    fontSize: 9,
    color: colors.textSecondary,
  },
  tileValBlue: {
    ...typography.h3,
    color: colors.pastelBlueText,
    marginTop: 2,
  },
  tileValMint: {
    ...typography.h3,
    color: colors.pastelMintText,
    marginTop: 2,
  },
  tileValPeach: {
    ...typography.h3,
    color: colors.pastelPeachText,
    marginTop: 2,
  },
  shareStatusBtn: {
    backgroundColor: colors.navy,
    minHeight: spacing.minTouchTarget,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
  },
  shareStatusText: {
    ...typography.bodyMedium,
    color: colors.textInverse,
  },
  searchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: spacing.md,
  },
  searchPill: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusPill,
    paddingHorizontal: spacing.md,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: colors.border,
    minHeight: 54,
    shadowColor: '#000',
    shadowOpacity: 0.04,
    shadowRadius: 6,
    elevation: 2,
  },
  searchIconWrap: {
    marginRight: 10,
  },
  searchTextWrap: {
    flex: 1,
  },
  searchPlaceholder: {
    ...typography.bodyMedium,
    color: colors.textPrimary,
  },
  searchSub: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
  },
  micCircle: {
    width: 52,
    height: 52,
    borderRadius: 26,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 6,
    elevation: 2,
  },
  chipRow: {
    gap: 8,
    paddingBottom: spacing.sm,
  },
  filterChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: spacing.radiusPill,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  filterChipGold: {
    backgroundColor: colors.goldPill,
    borderColor: colors.goldPill,
  },
  filterChipText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.textPrimary,
  },
  filterChipTextDark: {
    ...typography.caption,
    fontWeight: '800',
    color: colors.navy,
  },
  sosHeroSection: {
    alignItems: 'center',
    marginVertical: spacing.sm,
  },
  sosHaloOuter: {
    width: 146,
    height: 146,
    borderRadius: 73,
    backgroundColor: colors.sosHaloOuter,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sosHaloInner: {
    width: 122,
    height: 122,
    borderRadius: 61,
    backgroundColor: colors.sosHaloInner,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sosCircle: {
    width: 98,
    height: 98,
    borderRadius: 49,
    backgroundColor: colors.sosEmergency,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: colors.sosEmergency,
    shadowOpacity: 0.35,
    shadowRadius: 12,
    elevation: 6,
  },
  sosAlertMark: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '900',
    marginBottom: -2,
  },
  sosMainLabel: {
    color: '#FFFFFF',
    fontSize: 22,
    fontWeight: '900',
    letterSpacing: 1,
  },
  sosCaption: {
    ...typography.badge,
    color: colors.sosEmergency,
    marginTop: spacing.xs,
  },
  gridRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 10,
  },
  quickTile: {
    flex: 1,
    borderRadius: spacing.radiusLg,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    minHeight: 92,
    justifyContent: 'center',
  },
  tileBadgeIcon: {
    width: 32,
    height: 32,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
  },
  quickTitle: {
    ...typography.bodyMedium,
  },
  quickSub: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  navyBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: colors.navy,
    borderRadius: spacing.radiusLg,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    marginTop: spacing.md,
    minHeight: 68,
    shadowColor: colors.navy,
    shadowOpacity: 0.16,
    shadowRadius: 8,
    elevation: 4,
  },
  navyBannerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    flex: 1,
  },
  navyIconWell: {
    width: 40,
    height: 40,
    borderRadius: 12,
    backgroundColor: 'rgba(255,255,255,0.14)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  navyBannerTitle: {
    ...typography.h3,
    color: colors.textInverse,
  },
  navyBannerSub: {
    ...typography.caption,
    color: '#CBD5E1',
    marginTop: 2,
  },
  navyBannerArrow: {
    color: '#FFFFFF',
    fontSize: 24,
    fontWeight: '700',
  },
  sectionHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: spacing.lg,
    marginBottom: spacing.xs,
  },
  sectionTitle: {
    ...typography.h3,
    color: colors.navy,
  },
  seeAllText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.tealDark,
  },
  routeSummaryCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginTop: spacing.xs,
  },
  routeCardTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  routeProfileLabel: {
    ...typography.badge,
    color: colors.tealDark,
  },
  routeName: {
    ...typography.bodyMedium,
    color: colors.navy,
    marginTop: 2,
  },
  routeStatsLine: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 6,
  },
  homeRouteActionRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: spacing.md,
  },
  homeEvidenceBtn: {
    flex: 1,
    minHeight: 42,
    borderRadius: spacing.radiusMd,
    borderWidth: 1,
    borderColor: colors.navy,
    alignItems: 'center',
    justifyContent: 'center',
  },
  homeEvidenceBtnText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
  homeStartBtn: {
    flex: 1,
    minHeight: 42,
    borderRadius: spacing.radiusMd,
    backgroundColor: colors.navy,
    alignItems: 'center',
    justifyContent: 'center',
  },
  homeStartBtnText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.textInverse,
  },
  errorCard: {
    backgroundColor: colors.safetyLowBg,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    marginTop: spacing.xs,
  },
  errorTitle: {
    ...typography.bodyMedium,
    color: colors.safetyLow,
  },
  errorText: {
    ...typography.caption,
    color: colors.safetyLow,
    marginTop: 2,
  },
});
