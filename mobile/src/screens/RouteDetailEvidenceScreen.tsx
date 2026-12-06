import React from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
} from 'react-native';
import { RouteProp, useRoute, useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { SafetyScoreBadge } from '../components/SafetyScoreBadge';
import { EvidenceCoverageIndicator } from '../components/EvidenceCoverageIndicator';
import { AmenityStatusChip } from '../components/AmenityStatusChip';
import { WarningAlert } from '../components/WarningAlert';
import { MockBanner } from '../components/MockBanner';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type RouteDetailRouteProp = RouteProp<RootStackParamList, 'RouteDetailEvidence'>;
type NavigationProp = NativeStackNavigationProp<RootStackParamList>;

/**
 * Explainable Evidence Screen (aligned with Amisa's geospatial/scoring/safety_score.py
 * + Screenshot 182915.png stat pills & detail sheet)
 */
export const RouteDetailEvidenceScreen: React.FC = () => {
  const route = useRoute<RouteDetailRouteProp>();
  const navigation = useNavigation<NavigationProp>();
  const { routeState, startJourney, isMockMode, qaFlags } = useApp();

  const selectedRoute =
    routeState.routes.find((r) => r.id === route.params.routeId) || routeState.routes[0];

  if (!selectedRoute) {
    return (
      <SafeAreaView style={styles.safeArea}>
        <View style={styles.emptyContainer}>
          <Text style={styles.emptyText}>Route evidence not found.</Text>
        </View>
      </SafeAreaView>
    );
  }

  const { score_components, amenity_summary, source_timestamps } = selectedRoute;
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
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.headerCard}>
          <Text style={styles.profileLabel}>
            {selectedRoute.profile.toUpperCase()} • {selectedRoute.corridor_id}
          </Text>
          <Text style={styles.title}>{selectedRoute.name}</Text>

          {/* Stat Pills inspired by Screenshot 182915.png */}
          <View style={styles.pillRow}>
            <View style={styles.statPill}>
              <Text style={styles.statPillText}>
                ⏱ {Math.round(selectedRoute.duration_seconds / 60)} min
              </Text>
            </View>
            <View style={styles.statPill}>
              <Text style={styles.statPillText}>
                🛣 {(selectedRoute.distance_meters / 1000).toFixed(1)} km
              </Text>
            </View>
            <SafetyScoreBadge
              score={selectedRoute.estimated_safety_score}
              interpretation={selectedRoute.interpretation}
              profile={selectedRoute.profile}
            />
          </View>
        </View>

        {/* Amisa's 6 Explainable Geospatial Components */}
        <View style={styles.sectionCard}>
          <Text style={styles.sectionTitle}>Spatial Evidence Breakdown</Text>
          <Text style={styles.sectionSubtitle}>
            Score, coverage, uncertainty ({selectedRoute.uncertainty_level}), and data freshness
            remain strictly separated. Missing tags stay unknown.
          </Text>

          <View style={styles.componentList}>
            <ComponentBar
              label="OSM Street Lighting"
              value={score_components.osm_lighting}
              desc={
                score_components.explanations?.osm_lighting ||
                'Mapped OSM lit tags along route segments.'
              }
            />
            <ComponentBar
              label="VIIRS Ambient Radiance (~450 m)"
              value={score_components.viirs_ambient_radiance}
              desc={
                score_components.explanations?.viirs_ambient_radiance ||
                'Coarse satellite radiance; not proof of pedestrian-level streetlights.'
              }
              isCaveat
            />
            <ComponentBar
              label="Road Surface & Sidewalk"
              value={score_components.road_condition}
              desc={
                score_components.explanations?.road_condition ||
                'OSM surface and sidewalk presence tags.'
              }
            />
            <ComponentBar
              label="Nearby POI Presence (200 m)"
              value={score_components.poi_presence}
              desc={
                score_components.explanations?.poi_presence ||
                'Mapped OSM amenities and shops (proximity alone does not guarantee access).'
              }
            />
            <ComponentBar
              label="POI Open-Hours Coverage at ETA"
              value={score_components.poi_hours_activity}
              desc={
                score_components.explanations?.poi_hours_activity ||
                'Evaluated from listed OSM schedules; missing tags treated as unknown.'
              }
            />
            <ComponentBar
              label="Network Connectivity"
              value={score_components.network_connectivity}
              desc={
                score_components.explanations?.network_connectivity ||
                'Adjacent segments and dead-end topology.'
              }
            />
          </View>
        </View>

        {/* OSM Opening Hours Evaluation */}
        <View style={styles.sectionCard}>
          <Text style={styles.sectionTitle}>Amenity & Opening Hours at ETA</Text>
          <Text style={styles.sectionSubtitle}>
            Reported open based on listed OSM schedule; missing/unparseable is explicitly unknown.
          </Text>
          <AmenityStatusChip
            openCount={amenity_summary.open_count}
            closedCount={amenity_summary.closed_count}
            unknownCount={amenity_summary.unknown_count}
          />
          <View style={styles.amenityGrid}>
            <View style={[styles.amenityTile, { backgroundColor: colors.pastelBlue }]}>
              <Text style={styles.amenityNum}>{amenity_summary.police_count}</Text>
              <Text style={styles.amenityLabel}>Police</Text>
            </View>
            <View style={[styles.amenityTile, { backgroundColor: colors.safetyLowBg }]}>
              <Text style={styles.amenityNum}>{amenity_summary.hospital_count}</Text>
              <Text style={styles.amenityLabel}>Hospitals</Text>
            </View>
            <View style={[styles.amenityTile, { backgroundColor: colors.pastelMint }]}>
              <Text style={styles.amenityNum}>{amenity_summary.pharmacy_count}</Text>
              <Text style={styles.amenityLabel}>Pharmacies</Text>
            </View>
            <View style={[styles.amenityTile, { backgroundColor: colors.pastelPeach }]}>
              <Text style={styles.amenityNum}>{amenity_summary.transit_count}</Text>
              <Text style={styles.amenityLabel}>Transit</Text>
            </View>
          </View>
        </View>

        {/* Data Freshness & Timestamps */}
        <View style={styles.sectionCard}>
          <Text style={styles.sectionTitle}>Evidence Coverage & Source Timestamps</Text>
          <EvidenceCoverageIndicator coverage={selectedRoute.evidence_coverage} />
          <View style={styles.timestampList}>
            <TimestampRow label="OSM Extract" date={source_timestamps.osm_extract_date} />
            <TimestampRow
              label="NASA VIIRS"
              date={source_timestamps.viirs_observation_date || 'Omitted / Unavailable'}
            />
            <TimestampRow label="Review Corpus" date={source_timestamps.review_corpus_date} />
            <TimestampRow
              label="Crime Context"
              date={source_timestamps.crime_data_period || 'Excluded at segment scale'}
            />
          </View>
        </View>

        <WarningAlert warnings={[...selectedRoute.warnings, ...selectedRoute.limitations]} />

        <TouchableOpacity
          style={styles.reviewLinkButton}
          onPress={() =>
            navigation.navigate('ReviewInsights', {
              locationId: 'kmc_ward_063_park_street',
              areaName: selectedRoute.name,
            })
          }
        >
          <Text style={styles.reviewLinkText}>View Corridor Review Perceptions (NLP) →</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={styles.startButton}
          onPress={() => {
            startJourney(selectedRoute.id);
            navigation.navigate('MainTabs', { screen: 'HomeMap' });
          }}
        >
          <Text style={styles.startButtonText}>Start Monitored Journey</Text>
        </TouchableOpacity>
      </ScrollView>
    </SafeAreaView>
  );
};

const ComponentBar: React.FC<{
  label: string;
  value: number | null;
  desc: string;
  isCaveat?: boolean;
}> = ({ label, value, desc, isCaveat = false }) => {
  const isUnknown = value === null || value === undefined;
  const percentage = isUnknown ? 0 : Math.round(value * 100);

  return (
    <View style={styles.compContainer}>
      <View style={styles.compHeader}>
        <Text style={styles.compLabel}>{label}</Text>
        <Text style={[styles.compValue, isUnknown && styles.compUnknown]}>
          {isUnknown ? 'UNKNOWN' : `${percentage}%`}
        </Text>
      </View>
      <View style={styles.compTrack}>
        {!isUnknown && (
          <View
            style={[
              styles.compFill,
              { width: `${percentage}%` },
              isCaveat && { backgroundColor: colors.gold },
            ]}
          />
        )}
      </View>
      <Text style={styles.compDesc}>{desc}</Text>
    </View>
  );
};

const TimestampRow: React.FC<{ label: string; date: string }> = ({ label, date }) => (
  <View style={styles.tsRow}>
    <Text style={styles.tsLabel}>{label}:</Text>
    <Text style={styles.tsDate}>{date}</Text>
  </View>
);

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    padding: spacing.lg,
    paddingBottom: 40,
  },
  emptyContainer: {
    padding: spacing.xl,
    alignItems: 'center',
  },
  emptyText: {
    ...typography.body,
    color: colors.textMuted,
  },
  headerCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  profileLabel: {
    ...typography.badge,
    color: colors.tealDark,
  },
  title: {
    ...typography.h2,
    color: colors.navy,
    marginTop: 4,
  },
  pillRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginTop: spacing.md,
    alignItems: 'center',
  },
  statPill: {
    backgroundColor: colors.navy,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
  },
  statPillText: {
    ...typography.badge,
    color: '#FFFFFF',
  },
  sectionCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  sectionTitle: {
    ...typography.h3,
    color: colors.navy,
  },
  sectionSubtitle: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
    marginBottom: spacing.md,
  },
  componentList: {
    gap: spacing.md,
  },
  compContainer: {
    marginVertical: 2,
  },
  compHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 4,
  },
  compLabel: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.textPrimary,
  },
  compValue: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.tealDark,
  },
  compUnknown: {
    color: colors.unknownStatus,
  },
  compTrack: {
    height: 7,
    backgroundColor: colors.border,
    borderRadius: 99,
    overflow: 'hidden',
  },
  compFill: {
    height: '100%',
    backgroundColor: colors.teal,
    borderRadius: 99,
  },
  compDesc: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
    marginTop: 3,
  },
  amenityGrid: {
    flexDirection: 'row',
    gap: 8,
    marginTop: spacing.md,
  },
  amenityTile: {
    flex: 1,
    borderRadius: spacing.radiusMd,
    paddingVertical: spacing.sm,
    alignItems: 'center',
  },
  amenityNum: {
    ...typography.h3,
    color: colors.navy,
  },
  amenityLabel: {
    ...typography.caption,
    fontSize: 10,
    color: colors.textSecondary,
    fontWeight: '600',
  },
  timestampList: {
    marginTop: spacing.md,
    backgroundColor: colors.background,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    gap: 4,
  },
  tsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: 8,
  },
  tsLabel: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.textSecondary,
  },
  tsDate: {
    ...typography.caption,
    color: colors.navy,
    flexShrink: 1,
    textAlign: 'right',
  },
  reviewLinkButton: {
    backgroundColor: colors.primaryLight,
    minHeight: spacing.minTouchTarget,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: spacing.xs,
  },
  reviewLinkText: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  startButton: {
    backgroundColor: colors.navy,
    minHeight: 52,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: spacing.sm,
  },
  startButtonText: {
    ...typography.h3,
    color: '#FFFFFF',
  },
});
