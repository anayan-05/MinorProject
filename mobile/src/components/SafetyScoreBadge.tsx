import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';
import { RouteProfile, SafetyInterpretation } from '../types/api';

interface SafetyScoreBadgeProps {
  score: number | null; // 0-100 scale (or 0-1 normalized)
  interpretation?: SafetyInterpretation;
  profile?: RouteProfile;
  size?: 'small' | 'medium' | 'large';
}

export const SafetyScoreBadge: React.FC<SafetyScoreBadgeProps> = ({
  score,
  interpretation,
  profile,
  size = 'medium',
}) => {
  if (score === null || score === undefined || interpretation === 'insufficient_evidence') {
    return (
      <View style={[styles.badge, styles.unknownBadge]}>
        <Text style={[styles.text, styles.unknownText]}>Insufficient Evidence</Text>
      </View>
    );
  }

  const normalizedPct = score <= 1 ? Math.round(score * 100) : Math.round(score);

  let badgeStyle = styles.mediumBadge;
  let textStyle = styles.mediumText;

  if (interpretation === 'lower_concern' || profile === 'safest' || normalizedPct >= 65) {
    badgeStyle = styles.highBadge;
    textStyle = styles.highText;
  } else if (interpretation === 'higher_concern' || normalizedPct < 40) {
    badgeStyle = styles.lowBadge;
    textStyle = styles.lowText;
  }

  return (
    <View style={[styles.badge, badgeStyle, size === 'large' && styles.largeBadge]}>
      <Text style={[styles.text, textStyle, size === 'large' && styles.largeText]}>
        {normalizedPct}% Evidence Est.
      </Text>
    </View>
  );
};

const styles = StyleSheet.create({
  badge: {
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
    alignSelf: 'flex-start',
  },
  largeBadge: {
    paddingHorizontal: spacing.md,
    paddingVertical: 6,
  },
  highBadge: {
    backgroundColor: colors.safetyHighBg,
  },
  highText: {
    color: colors.tealDark,
  },
  mediumBadge: {
    backgroundColor: colors.safetyMediumBg,
  },
  mediumText: {
    color: '#B45309',
  },
  lowBadge: {
    backgroundColor: colors.safetyLowBg,
  },
  lowText: {
    color: colors.safetyLow,
  },
  unknownBadge: {
    backgroundColor: colors.unknownStatusBg,
  },
  unknownText: {
    color: colors.unknownStatus,
  },
  text: {
    ...typography.badge,
  },
  largeText: {
    fontSize: 13,
    lineHeight: 16,
  },
});
