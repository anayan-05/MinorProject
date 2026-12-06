import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

interface EvidenceCoverageIndicatorProps {
  coverage: number; // 0.0 to 1.0
  compact?: boolean;
}

export const EvidenceCoverageIndicator: React.FC<EvidenceCoverageIndicatorProps> = ({
  coverage,
  compact = false,
}) => {
  const percentage = Math.max(0, Math.min(100, Math.round(coverage * 100)));

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.label}>Evidence Coverage</Text>
        <Text style={styles.value}>{percentage}% mapped</Text>
      </View>
      <View style={styles.track}>
        <View style={[styles.bar, { width: `${percentage}%` }]} />
      </View>
      {!compact && (
        <Text style={styles.caveat}>
          Missing OSM/VIIRS/review data is treated as unknown, never presumed safe.
        </Text>
      )}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    marginVertical: spacing.xs,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 5,
  },
  label: {
    ...typography.caption,
    color: colors.textSecondary,
    fontWeight: '600',
  },
  value: {
    ...typography.caption,
    color: colors.navy,
    fontWeight: '700',
  },
  track: {
    height: 7,
    backgroundColor: colors.border,
    borderRadius: 99,
    overflow: 'hidden',
  },
  bar: {
    height: '100%',
    backgroundColor: colors.teal,
    borderRadius: 99,
  },
  caveat: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
    marginTop: 4,
  },
});
