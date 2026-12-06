import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  ActivityIndicator,
} from 'react-native';
import { RouteProp, useRoute } from '@react-navigation/native';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/apiClient';
import { ReviewAnalysisResponse, ReviewAspect } from '../types/api';
import { MockBanner } from '../components/MockBanner';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type ReviewRouteProp = RouteProp<RootStackParamList, 'ReviewInsights'>;

const CANONICAL_ASPECTS: ReviewAspect[] = [
  'lighting',
  'crowd_activity',
  'police_presence',
  'transport_access',
  'road_condition',
  'isolation',
  'commercial_activity',
  'general_environment',
];

/**
 * Review Perception Intelligence Screen
 * Strictly aligned with Anayan's docs/nlp/api_contract.md:
 * - Consumes `results` array, `model_version`, `model_domain`, `is_mock`, `limitations`
 * - Highlights subjective perception disclaimer & source_date
 */
export const ReviewInsightsScreen: React.FC = () => {
  const route = useRoute<ReviewRouteProp>();
  const { isMockMode } = useApp();
  const [data, setData] = useState<ReviewAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [selectedAspect, setSelectedAspect] = useState<string | null>(null);

  useEffect(() => {
    const fetchReviews = async () => {
      setIsLoading(true);
      try {
        const res = await apiClient.analyseReviews(
          route.params?.locationId || 'kmc_ward_063_park_street'
        );
        setData(res);
      } catch {
        // Fallback handled in client
      } finally {
        setIsLoading(false);
      }
    };
    fetchReviews();
  }, [route.params, isMockMode]);

  const results = data?.results || [];
  const filtered = selectedAspect
    ? results.filter((r) => r.aspect === selectedAspect)
    : results;

  const isMockBanner = data ? Boolean(data.is_mock) : isMockMode;
  const fallbackBannerMsg =
    data?.is_mock && !isMockMode && data?.warnings?.[0] ? data.warnings[0] : undefined;

  return (
    <SafeAreaView style={styles.safeArea}>
      <MockBanner isMock={isMockBanner} message={fallbackBannerMsg} />
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.headerCard}>
          <Text style={styles.title}>Local Review Perceptions</Text>
          <Text style={styles.areaTag}>
            Corridor: {route.params?.areaName || data?.location_id || 'kmc_ward_063_park_street'}
          </Text>
          <Text style={styles.modelTag}>
            Model: {data?.model_version || 'pathpilot-distilroberta-base-absa'} •{' '}
            {data?.model_domain || 'transfer_benchmark'}
          </Text>
        </View>

        {/* Epistemic Caveat Banner */}
        <View style={styles.caveatCard}>
          <Text style={styles.caveatTitle}>Perception Evidence Only (Not Safety Score)</Text>
          <Text style={styles.caveatText}>
            Reviews reflect subjective contributor perceptions, not verified crime facts.
            {data?.warnings?.[0] ? `\n${data.warnings[0]}` : ''}
          </Text>
        </View>

        {/* Aspect Filter Pills (inspired by Screenshot 182848.png & 183014.png) */}
        <Text style={styles.filterTitle}>Canonical Aspects (ml/nlp/labels.py)</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.chipScroll}>
          <TouchableOpacity
            style={[styles.chip, selectedAspect === null && styles.chipActive]}
            onPress={() => setSelectedAspect(null)}
          >
            <Text style={[styles.chipText, selectedAspect === null && styles.chipTextActive]}>
              All ({results.length})
            </Text>
          </TouchableOpacity>
          {CANONICAL_ASPECTS.map((asp) => (
            <TouchableOpacity
              key={asp}
              style={[styles.chip, selectedAspect === asp && styles.chipActive]}
              onPress={() => setSelectedAspect(asp)}
            >
              <Text style={[styles.chipText, selectedAspect === asp && styles.chipTextActive]}>
                {asp.replace('_', ' ')}
              </Text>
            </TouchableOpacity>
          ))}
        </ScrollView>

        {isLoading ? (
          <View style={styles.loadingBox}>
            <ActivityIndicator size="large" color={colors.navy} />
          </View>
        ) : (
          <View style={styles.obsList}>
            {filtered.map((obs) => (
              <View key={obs.review_id} style={styles.obsCard}>
                <View style={styles.obsHeader}>
                  <Text style={styles.obsAspect}>{obs.aspect.replace('_', ' ').toUpperCase()}</Text>
                  <SentimentBadge sentiment={obs.sentiment} confidence={obs.confidence} />
                </View>
                <Text style={styles.obsQuote}>"{obs.evidence_text}"</Text>
                <View style={styles.obsFooter}>
                  <Text style={styles.obsMeta}>
                    Date: {obs.source_date ? obs.source_date.slice(0, 10) : 'Unknown'}
                  </Text>
                  <Text style={styles.obsMeta}>
                    {obs.anonymised ? '✓ Anonymised' : 'Raw'} • {obs.source_id}
                  </Text>
                </View>
              </View>
            ))}

            {filtered.length === 0 && (
              <View style={styles.emptyBox}>
                <Text style={styles.emptyText}>
                  No observations for this aspect in current fixture (status: unknown).
                </Text>
              </View>
            )}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
};

const SentimentBadge: React.FC<{ sentiment: string; confidence: number }> = ({
  sentiment,
  confidence,
}) => {
  const isPos = sentiment === 'positive';
  const isNeg = sentiment === 'negative';

  const badgeBg = isPos
    ? colors.safetyHighBg
    : isNeg
    ? colors.safetyLowBg
    : colors.surfaceSubtle;
  const badgeColor = isPos
    ? colors.tealDark
    : isNeg
    ? colors.safetyLow
    : colors.textSecondary;

  return (
    <View style={[styles.sentBadge, { backgroundColor: badgeBg }]}>
      <Text style={[styles.sentText, { color: badgeColor }]}>
        {sentiment.toUpperCase()} • {Math.round(confidence * 100)}%
      </Text>
    </View>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    padding: spacing.lg,
    paddingBottom: 40,
  },
  headerCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  title: {
    ...typography.h2,
    color: colors.navy,
  },
  areaTag: {
    ...typography.bodyMedium,
    color: colors.tealDark,
    marginTop: 4,
  },
  modelTag: {
    ...typography.caption,
    color: colors.textMuted,
    marginTop: 2,
  },
  caveatCard: {
    backgroundColor: colors.warmCream,
    borderColor: '#FDE68A',
    borderWidth: 1,
    padding: spacing.md,
    borderRadius: spacing.radiusMd,
    marginBottom: spacing.md,
  },
  caveatTitle: {
    ...typography.caption,
    fontWeight: '700',
    color: '#92400E',
    marginBottom: 2,
  },
  caveatText: {
    ...typography.caption,
    color: '#78350F',
    lineHeight: 16,
  },
  filterTitle: {
    ...typography.badge,
    color: colors.textSecondary,
    marginBottom: spacing.xs,
  },
  chipScroll: {
    flexDirection: 'row',
    marginBottom: spacing.md,
  },
  chip: {
    paddingHorizontal: spacing.md,
    paddingVertical: 8,
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusPill,
    borderWidth: 1,
    borderColor: colors.border,
    marginRight: 8,
  },
  chipActive: {
    backgroundColor: colors.goldPill,
    borderColor: colors.gold,
  },
  chipText: {
    ...typography.caption,
    color: colors.textSecondary,
    fontWeight: '700',
  },
  chipTextActive: {
    color: colors.navy,
  },
  loadingBox: {
    padding: spacing.xxl,
    alignItems: 'center',
  },
  obsList: {
    gap: spacing.sm,
  },
  obsCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  obsHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.xs,
  },
  obsAspect: {
    ...typography.badge,
    color: colors.navy,
  },
  sentBadge: {
    paddingHorizontal: 10,
    paddingVertical: 3,
    borderRadius: spacing.radiusPill,
  },
  sentText: {
    ...typography.badge,
    fontSize: 10,
  },
  obsQuote: {
    ...typography.body,
    color: colors.textPrimary,
    marginVertical: spacing.xs,
  },
  obsFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: spacing.xs,
    borderTopWidth: 1,
    borderTopColor: colors.surfaceSubtle,
    paddingTop: spacing.xs,
  },
  obsMeta: {
    ...typography.caption,
    fontSize: 10,
    color: colors.textMuted,
  },
  emptyBox: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.xl,
    alignItems: 'center',
  },
  emptyText: {
    ...typography.body,
    color: colors.textMuted,
    textAlign: 'center',
  },
});
