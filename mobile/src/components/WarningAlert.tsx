import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

interface WarningAlertProps {
  warnings: string[];
}

export const WarningAlert: React.FC<WarningAlertProps> = ({ warnings }) => {
  if (!warnings || warnings.length === 0) return null;

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Evidence & Data Caveats</Text>
      {warnings.map((warn, idx) => (
        <View key={idx} style={styles.itemRow}>
          <Text style={styles.bullet}>•</Text>
          <Text style={styles.itemText}>{warn}</Text>
        </View>
      ))}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    backgroundColor: colors.warmCream,
    borderColor: '#FDE68A',
    borderWidth: 1,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    marginVertical: spacing.xs,
  },
  title: {
    ...typography.caption,
    fontWeight: '700',
    color: '#92400E',
    marginBottom: 4,
  },
  itemRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginTop: 2,
  },
  bullet: {
    ...typography.caption,
    color: colors.gold,
    marginRight: 6,
    fontWeight: '800',
  },
  itemText: {
    ...typography.caption,
    color: '#78350F',
    flex: 1,
  },
});
