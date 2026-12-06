import React from 'react';
import { View, Text, StyleSheet, Modal, TouchableOpacity } from 'react-native';
import { AudioAnalysisResponse } from '../types/api';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

/**
 * Mandatory User Confirmation Advisory Sheet
 * Strictly adheres to Debajyoti's docs/audio/privacy_and_android_constraints.md Section 5:
 * - Never triggers automatic SOS
 * - Displays cue name, confidence, limitations
 * - Actions: [I am Safe], [View Emergency Resources], [Open SOS Confirmation Screen]
 */
interface AudioAdvisoryModalProps {
  visible: boolean;
  analysis: AudioAnalysisResponse | null;
  onDismissSafe: () => void;
  onViewEmergency: () => void;
  onOpenSos: () => void;
}

export const AudioAdvisoryModal: React.FC<AudioAdvisoryModalProps> = ({
  visible,
  analysis,
  onDismissSafe,
  onViewEmergency,
  onOpenSos,
}) => {
  if (!analysis || analysis.detected_cues.length === 0) return null;
  const topCue = analysis.detected_cues[0];
  const cueLabel = topCue.cue.replace(/_/g, ' ').toUpperCase();
  const confidencePct = Math.round(topCue.confidence * 100);

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onDismissSafe}>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <View style={styles.handle} />
          <View style={styles.alertBadge}>
            <Text style={styles.alertBadgeText}>ADVISORY ACOUSTIC CUE</Text>
          </View>
          <Text style={styles.title}>Possible sound detected: {cueLabel}</Text>
          <Text style={styles.confidence}>
            Statistical Confidence: {confidencePct}% (Advisory only — never proof of danger)
          </Text>

          <Text style={styles.question}>Are you safe?</Text>

          <View style={styles.buttonRow}>
            <TouchableOpacity style={styles.safeButton} onPress={onDismissSafe}>
              <Text style={styles.safeButtonText}>I am Safe</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.resourcesButton} onPress={onViewEmergency}>
              <Text style={styles.resourcesButtonText}>View Emergency Res.</Text>
            </TouchableOpacity>
          </View>

          <TouchableOpacity style={styles.sosButton} onPress={onOpenSos}>
            <Text style={styles.sosButtonText}>Open SOS Confirmation Screen</Text>
          </TouchableOpacity>

          <Text style={styles.disclaimer}>
            Audio alone never triggers SOS or dispatches emergency contacts. Confirmation required: {String(analysis.requires_user_confirmation)}.
          </Text>
        </View>
      </View>
    </Modal>
  );
};

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(11, 37, 69, 0.55)',
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: 26,
    borderTopRightRadius: 26,
    padding: spacing.xl,
    paddingBottom: 32,
  },
  handle: {
    width: 44,
    height: 4,
    backgroundColor: colors.borderStrong,
    borderRadius: 2,
    alignSelf: 'center',
    marginBottom: spacing.md,
  },
  alertBadge: {
    backgroundColor: colors.goldSoft,
    alignSelf: 'flex-start',
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
    marginBottom: spacing.sm,
  },
  alertBadgeText: {
    ...typography.badge,
    color: '#92400E',
  },
  title: {
    ...typography.h2,
    color: colors.textPrimary,
  },
  confidence: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 4,
  },
  question: {
    ...typography.h3,
    color: colors.navy,
    marginTop: spacing.lg,
    marginBottom: spacing.md,
  },
  buttonRow: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  safeButton: {
    flex: 1,
    minHeight: spacing.minTouchTarget,
    backgroundColor: colors.tealLight,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.sm,
  },
  safeButtonText: {
    ...typography.bodyMedium,
    color: colors.tealDark,
  },
  resourcesButton: {
    flex: 1,
    minHeight: spacing.minTouchTarget,
    backgroundColor: colors.surfaceSubtle,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.sm,
    borderWidth: 1,
    borderColor: colors.borderStrong,
  },
  resourcesButtonText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.textPrimary,
    textAlign: 'center',
  },
  sosButton: {
    minHeight: spacing.minTouchTarget,
    backgroundColor: colors.navy,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: spacing.sm,
  },
  sosButtonText: {
    ...typography.bodyMedium,
    color: colors.textInverse,
  },
  disclaimer: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
    marginTop: spacing.md,
    textAlign: 'center',
  },
});
