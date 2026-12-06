import React from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  SafeAreaView,
  ActivityIndicator,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { MapViewSpike } from '../components/MapViewSpike';
import { SafetyScoreBadge } from '../components/SafetyScoreBadge';
import { EvidenceCoverageIndicator } from '../components/EvidenceCoverageIndicator';
import { AmenityStatusChip } from '../components/AmenityStatusChip';
import { WarningAlert } from '../components/WarningAlert';
import { MockBanner } from '../components/MockBanner';
import { LocationPinIcon, SlidersIcon } from '../components/AppIcons';
import { RouteItem } from '../types/api';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;

/**
 * Route Comparison Screen (inspired by Screenshot 183905.png screen 3: Map + "Routes for you" sheet)
 */
export const RouteAlternativesScreen: React.FC = () => {
  const navigation = useNavigation<NavigationProp>();
  const {
    routeState,
    selectRoute,
    startJourney,
    fetchRouteAlternatives,
    nearbyPlaces,
    isMockMode,
    qaFlags,
  } = useApp();

  const handleStartJourney = (route: RouteItem) => {
    startJourney(route.id);
    navigation.navigate('MainTabs', { screen: 'HomeMap' });
  };

  const showMockBanner = isMockMode || routeState.isMockData;
  const mockBannerMessage =
    !isMockMode && routeState.isMockData && routeState.fallbackReason
      ? `LIVE BACKEND FALLBACK • ${routeState.fallbackReason}`
      : undefined;

  return (
    <SafeAreaView style={styles.safeArea}>
      <MockBanner
        isMock={showMockBanner}
        isOffline={qaFlags.simulateOffline}
        isStale={routeState.isStale}
        message={mockBannerMessage}
      />

      <ScrollView contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
        {/* Top Destination Pill */}
        <TouchableOpacity
          style={styles.topDestBar}
          onPress={() => navigation.navigate('DestinationSearch')}
        >
          <View style={styles.topDestLeft}>
            <LocationPinIcon size={15} color={colors.teal} />
            <Text style={styles.topDestText} numberOfLines={1}>
              {routeState.origin?.name} → {routeState.destination?.name}
            </Text>
          </View>
          <View style={styles.editBadge}>
            <SlidersIcon size={14} color={colors.navy} />
            <Text style={styles.editText}>Edit</Text>
          </View>
        </TouchableOpacity>

        {/* Interactive Map */}
        <MapViewSpike
          origin={routeState.origin?.coordinate || [88.3516, 22.5535]}
          destination={routeState.destination?.coordinate || [88.4326, 22.5769]}
          originName={routeState.origin?.name}
          destinationName={routeState.destination?.name}
          routes={routeState.routes}
          selectedRouteId={routeState.selectedRouteId}
          nearbyPlaces={nearbyPlaces}
          onSelectRoute={selectRoute}
          height={210}
        />

        {/* Rounded Bottom Sheet Header Container (01.40.53 (2).jpeg screen 3) */}
        <View style={styles.sheetContainer}>
          <View style={styles.sheetHandle} />
          <View style={styles.sheetHeader}>
            <Text style={styles.sheetTitle}>Routes for you</Text>
            <Text style={styles.sheetCount}>
              {routeState.routes.length} distinct{' '}
              {routeState.routes.length === 1 ? 'route' : 'routes'} found
            </Text>
          </View>
        </View>

        {routeState.isLoading && (
          <View style={styles.stateCard}>
            <ActivityIndicator size="large" color={colors.navy} />
            <Text style={styles.stateText}>Evaluating Kolkata OSM & safety evidence...</Text>
          </View>
        )}

        {!routeState.isLoading && routeState.routes.length === 0 && (
          <View style={styles.stateCard}>
            <Text style={styles.emptyTitle}>No Distinct Routes Found</Text>
            <Text style={styles.stateText}>
              {routeState.error || 'Try selecting another origin or destination landmark.'}
            </Text>
            <TouchableOpacity style={styles.retryBtn} onPress={fetchRouteAlternatives}>
              <Text style={styles.retryBtnText}>Retry Route Search</Text>
            </TouchableOpacity>
          </View>
        )}

        {routeState.routes.map((route) => {
          const isSelected = route.id === routeState.selectedRouteId;
          const isSafest = route.profile === 'safest';

          return (
            <View
              key={route.id}
              style={[
                styles.routeCard,
                isSelected && styles.routeCardSelected,
              ]}
            >
              <TouchableOpacity
                onPress={() => selectRoute(route.id)}
                activeOpacity={0.85}
              >
                <View style={styles.cardTopRow}>
                  <View style={styles.titleCluster}>
                    <View style={styles.badgeRow}>
                      <Text style={styles.routeTitle}>{route.name}</Text>
                      {isSafest && (
                        <View style={styles.recommendedPill}>
                          <Text style={styles.recommendedText}>RECOMMENDED</Text>
                        </View>
                      )}
                    </View>
                    <Text style={styles.profileSubtitle}>
                      Profile: {route.profile.toUpperCase()} • Uncertainty: {route.uncertainty_level.toUpperCase()}
                    </Text>
                  </View>
                  <SafetyScoreBadge
                    score={route.estimated_safety_score}
                    interpretation={route.interpretation}
                    profile={route.profile}
                  />
                </View>

                <Text style={styles.description}>{route.description}</Text>

                {/* Metrics Line */}
                <View style={styles.metricsRow}>
                  <Text style={styles.metricText}>
                    ⏱ {Math.round(route.duration_seconds / 60)} min
                  </Text>
                  <Text style={styles.metricText}>
                    • {(route.distance_meters / 1000).toFixed(1)} km
                  </Text>
                  <Text style={styles.metricText}>
                    • 🛡 {route.amenity_summary.police_count} police / 🏥 {route.amenity_summary.hospital_count} hosp.
                  </Text>
                </View>

                <EvidenceCoverageIndicator coverage={route.evidence_coverage} compact />

                <AmenityStatusChip
                  openCount={route.amenity_summary.open_count}
                  closedCount={route.amenity_summary.closed_count}
                  unknownCount={route.amenity_summary.unknown_count}
                />

                <WarningAlert warnings={route.warnings} />
              </TouchableOpacity>

              <View style={styles.actionRow}>
                <TouchableOpacity
                  style={styles.evidenceBtn}
                  onPress={() =>
                    navigation.navigate('RouteDetailEvidence', { routeId: route.id })
                  }
                >
                  <Text style={styles.evidenceBtnText}>Evidence Details</Text>
                </TouchableOpacity>
                <TouchableOpacity
                  style={styles.startJourneyBtn}
                  onPress={() => handleStartJourney(route)}
                >
                  <Text style={styles.startJourneyText}>START JOURNEY</Text>
                </TouchableOpacity>
              </View>
            </View>
          );
        })}
      </ScrollView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    padding: spacing.lg,
    paddingBottom: 100,
  },
  topDestBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusPill,
    paddingHorizontal: spacing.md,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.xs,
    shadowColor: '#000',
    shadowOpacity: 0.04,
    shadowRadius: 6,
    elevation: 2,
  },
  topDestLeft: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    marginRight: spacing.sm,
  },
  topDestText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
    flex: 1,
  },
  editBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: colors.warmCream,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: spacing.radiusPill,
  },
  editText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
  sheetContainer: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    paddingHorizontal: spacing.md,
    paddingTop: spacing.sm,
    paddingBottom: spacing.xs,
    marginTop: spacing.md,
    marginBottom: spacing.sm,
    borderWidth: 1,
    borderColor: colors.border,
  },
  sheetHandle: {
    width: 38,
    height: 4,
    borderRadius: 2,
    backgroundColor: colors.borderStrong,
    alignSelf: 'center',
    marginBottom: spacing.xs,
  },
  sheetHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'baseline',
    paddingVertical: spacing.xs,
  },
  sheetTitle: {
    ...typography.h2,
    color: colors.navy,
  },
  sheetCount: {
    ...typography.caption,
    color: colors.textMuted,
    fontWeight: '600',
  },
  stateCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.xl,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    marginTop: spacing.sm,
  },
  emptyTitle: {
    ...typography.h3,
    color: colors.safetyLow,
    marginBottom: 4,
  },
  stateText: {
    ...typography.body,
    color: colors.textSecondary,
    textAlign: 'center',
    marginTop: spacing.xs,
  },
  retryBtn: {
    marginTop: spacing.md,
    backgroundColor: colors.navy,
    paddingHorizontal: spacing.lg,
    paddingVertical: 10,
    borderRadius: spacing.radiusPill,
  },
  retryBtnText: {
    ...typography.caption,
    fontWeight: '700',
    color: '#FFFFFF',
  },
  routeCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  routeCardSelected: {
    borderColor: colors.navy,
    borderWidth: 2,
  },
  cardTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    gap: 8,
  },
  titleCluster: {
    flex: 1,
  },
  badgeRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    gap: 6,
  },
  routeTitle: {
    ...typography.h3,
    color: colors.navy,
  },
  recommendedPill: {
    backgroundColor: colors.tealLight,
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: spacing.radiusPill,
  },
  recommendedText: {
    ...typography.badge,
    fontSize: 9,
    color: colors.tealDark,
  },
  profileSubtitle: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
    marginTop: 2,
  },
  description: {
    ...typography.body,
    color: colors.textSecondary,
    marginVertical: spacing.xs,
  },
  metricsRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginVertical: spacing.xs,
  },
  metricText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
  actionRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: spacing.sm,
  },
  evidenceBtn: {
    flex: 1,
    minHeight: spacing.minTouchTarget,
    backgroundColor: colors.surfaceSubtle,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.borderStrong,
  },
  evidenceBtnText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
  startJourneyBtn: {
    flex: 1.3,
    minHeight: spacing.minTouchTarget,
    backgroundColor: colors.navy,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
  },
  startJourneyText: {
    ...typography.badge,
    fontSize: 12,
    color: '#FFFFFF',
  },
});
