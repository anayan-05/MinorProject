import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

interface AmenityStatusChipProps {
  openCount: number;
  closedCount: number;
  unknownCount: number;
}

export const AmenityStatusChip: React.FC<AmenityStatusChipProps> = ({
  openCount,
  closedCount,
  unknownCount,
}) => {
  return (
    <View style={styles.container}>
      <View style={[styles.chip, styles.openChip]}>
        <Text style={styles.openText}>Reported Open: {openCount}</Text>
      </View>
      <View style={[styles.chip, styles.closedChip]}>
        <Text style={styles.closedText}>Closed: {closedCount}</Text>
      </View>
      <View style={[styles.chip, styles.unknownChip]}>
        <Text style={styles.unknownText}>Unknown Hours: {unknownCount}</Text>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginVertical: spacing.xs,
  },
  chip: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
  },
  openChip: {
    backgroundColor: colors.reportedOpenBg,
  },
  openText: {
    ...typography.caption,
    fontSize: 11,
    color: colors.tealDark,
    fontWeight: '700',
  },
  closedChip: {
    backgroundColor: colors.reportedClosedBg,
  },
  closedText: {
    ...typography.caption,
    fontSize: 11,
    color: colors.reportedClosed,
    fontWeight: '700',
  },
  unknownChip: {
    backgroundColor: colors.unknownStatusBg,
  },
  unknownText: {
    ...typography.caption,
    fontSize: 11,
    color: colors.unknownStatus,
    fontWeight: '700',
  },
});
