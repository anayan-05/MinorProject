import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

interface MockBannerProps {
  isMock: boolean;
  isOffline?: boolean;
  isStale?: boolean;
  message?: string;
}

export const MockBanner: React.FC<MockBannerProps> = ({
  isMock,
  isOffline = false,
  isStale = false,
  message,
}) => {
  if (!isMock && !isOffline && !isStale) return null;

  const displayMsg =
    message ||
    (isOffline
      ? 'OFFLINE FALLBACK • Cached Kolkata Data (is_mock: true)'
      : isStale
      ? 'STALE DATA WARNING • Source timestamps > 14 days old'
      : 'DEMO / MOCK MODE (is_mock: true) • Kolkata Verification Fixtures');

  return (
    <View style={[styles.container, isStale && styles.staleContainer]}>
      <View style={[styles.dot, isStale && styles.staleDot]} />
      <Text style={[styles.text, isStale && styles.staleText]} numberOfLines={1}>
        {displayMsg}
      </Text>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    backgroundColor: colors.goldSoft,
    borderBottomWidth: 1,
    borderBottomColor: '#FCD34D',
    paddingVertical: 6,
    paddingHorizontal: spacing.md,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  staleContainer: {
    backgroundColor: colors.safetyLowBg,
    borderBottomColor: '#FCA5A5',
  },
  dot: {
    width: 7,
    height: 7,
    borderRadius: 4,
    backgroundColor: colors.gold,
  },
  staleDot: {
    backgroundColor: colors.safetyLow,
  },
  text: {
    ...typography.badge,
    fontSize: 10,
    color: '#92400E',
  },
  staleText: {
    color: colors.safetyLow,
  },
});
