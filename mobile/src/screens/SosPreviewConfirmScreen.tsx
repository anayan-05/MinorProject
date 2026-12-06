import React, { useState, useEffect, useRef } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  Switch,
  Alert,
  Vibration,
} from 'react-native';
import { useApp } from '../context/AppContext';
import { sosService, SosPreviewData } from '../services/sosService';
import { SosResponse } from '../types/api';
import { MockBanner } from '../components/MockBanner';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

export const SosPreviewConfirmScreen: React.FC = () => {
  const { routeState } = useApp();

  const [testMode, setTestMode] = useState<boolean>(true);
  const [countdown, setCountdown] = useState<number | null>(null);
  const [isSending, setIsSending] = useState<boolean>(false);
  const [sosResult, setSosResult] = useState<SosResponse | null>(null);

  const countdownTimerRef = useRef<any>(null);

  const currentCoord = routeState.origin?.coordinate || [88.3516, 22.5535];
  const locationName = routeState.origin?.name || 'Park Street Metro, Kolkata';

  const preview: SosPreviewData = sosService.buildPreview(
    currentCoord,
    locationName,
    testMode
  );

  useEffect(() => {
    return () => {
      if (countdownTimerRef.current) clearInterval(countdownTimerRef.current);
    };
  }, []);

  const handleStartCountdown = () => {
    setCountdown(5);
    setSosResult(null);
    try {
      Vibration.vibrate(150);
    } catch {}

    countdownTimerRef.current = setInterval(() => {
      setCountdown((prev) => {
        if (prev === null || prev <= 1) {
          clearInterval(countdownTimerRef.current);
          countdownTimerRef.current = null;
          handleConfirmedSend();
          return null;
        }
        return prev - 1;
      });
    }, 1000);
  };

  const handleCancelCountdown = () => {
    if (countdownTimerRef.current) {
      clearInterval(countdownTimerRef.current);
      countdownTimerRef.current = null;
    }
    setCountdown(null);
    setSosResult({
      schema_version: '1.0.0',
      generated_at: new Date().toISOString(),
      is_mock: testMode,
      request_id: 'sos_cancelled_by_user',
      status: 'cancelled',
      timestamp: new Date().toISOString(),
      recipients_notified: [],
      message: 'SOS cancelled before dispatch. Nothing was sent.',
    });
  };

  const handleConfirmedSend = async () => {
    setIsSending(true);
    try {
      const res = await sosService.executeSos(preview);
      setSosResult(res);
    } catch (err) {
      Alert.alert('SOS Failed', (err as Error).message);
    } finally {
      setIsSending(false);
    }
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <MockBanner isMock={Boolean(sosResult?.is_mock ?? testMode)} />
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.header}>
          <Text style={styles.title}>SOS Preview & Confirmation</Text>
          <Text style={styles.subtitle}>
            Review exact coordinates, recipients, and payload before confirming.
          </Text>
        </View>

        <View style={styles.modeCard}>
          <View style={{ flex: 1, marginRight: 12 }}>
            <Text style={styles.modeTitle}>
              {testMode ? 'DEMO / TEST MODE (Default)' : 'LIVE SHARE MODE'}
            </Text>
            <Text style={styles.modeDesc}>
              {testMode
                ? 'Uses /api/v1/sos/test and labels payload [TEST DEMO].'
                : 'Uses /api/v1/sos/share when authorised backend is connected.'}
            </Text>
          </View>
          <Switch
            value={testMode}
            onValueChange={setTestMode}
            trackColor={{ false: colors.sosEmergency, true: colors.sosTest }}
            thumbColor="#FFFFFF"
          />
        </View>

        <View style={styles.previewCard}>
          <Text style={styles.previewLabel}>DATA PREVIEW (NOT YET SENT)</Text>
          <Text style={styles.fieldTitle}>Origin Location</Text>
          <Text style={styles.fieldValue}>{preview.locationAddress}</Text>
          <Text style={styles.fieldMeta}>
            WGS84: [{preview.coordinates[0].toFixed(5)}, {preview.coordinates[1].toFixed(5)}] • Battery: {preview.batteryLevel}%
          </Text>

          <Text style={[styles.fieldTitle, { marginTop: 12 }]}>
            Recipients ({preview.recipients.length})
          </Text>
          {preview.recipients.map((c) => (
            <Text key={c.id} style={styles.recipientText}>
              • {c.name} ({c.phone})
            </Text>
          ))}

          <Text style={[styles.fieldTitle, { marginTop: 12 }]}>Message Content</Text>
          <View style={styles.msgBox}>
            <Text style={styles.msgText}>{preview.messageText}</Text>
          </View>
        </View>

        {countdown !== null && (
          <View style={styles.countdownCard}>
            <Text style={styles.countdownNum}>{countdown}</Text>
            <Text style={styles.countdownText}>Sending after countdown unless cancelled...</Text>
            <TouchableOpacity style={styles.cancelBtn} onPress={handleCancelCountdown}>
              <Text style={styles.cancelBtnText}>CANCEL SOS</Text>
            </TouchableOpacity>
          </View>
        )}

        {countdown === null && !isSending && (
          <TouchableOpacity
            style={[styles.triggerBtn, testMode ? styles.testBtn : styles.liveBtn]}
            onPress={handleStartCountdown}
          >
            <Text style={styles.triggerBtnText}>
              {testMode ? 'Confirm Test SOS (5s Countdown)' : 'CONFIRM & SEND SOS'}
            </Text>
          </TouchableOpacity>
        )}

        {isSending && (
          <View style={styles.sendingBox}>
            <Text style={styles.sendingText}>Awaiting backend confirmation...</Text>
          </View>
        )}

        {sosResult && (
          <View
            style={[
              styles.receiptCard,
              sosResult.status === 'failed' || sosResult.status === 'cancelled'
                ? styles.receiptWarn
                : styles.receiptOk,
            ]}
          >
            <Text style={styles.receiptStatus}>STATUS: {sosResult.status.toUpperCase()}</Text>
            <Text style={styles.receiptMsg}>{sosResult.message}</Text>
            <Text style={styles.receiptTime}>Timestamp: {sosResult.timestamp}</Text>
          </View>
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
  content: {
    padding: spacing.lg,
    paddingBottom: 40,
  },
  header: {
    marginBottom: spacing.md,
  },
  title: {
    ...typography.h2,
    color: colors.navy,
  },
  subtitle: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  modeCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    padding: spacing.md,
    borderRadius: spacing.radiusMd,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  modeTitle: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  modeDesc: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  previewCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  previewLabel: {
    ...typography.badge,
    color: colors.tealDark,
    marginBottom: spacing.sm,
  },
  fieldTitle: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.textSecondary,
  },
  fieldValue: {
    ...typography.bodyMedium,
    color: colors.navy,
    marginTop: 2,
  },
  fieldMeta: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
  },
  recipientText: {
    ...typography.caption,
    color: colors.textPrimary,
    marginTop: 2,
  },
  msgBox: {
    backgroundColor: colors.background,
    borderRadius: spacing.radiusSm,
    padding: spacing.sm,
    marginTop: 4,
    borderWidth: 1,
    borderColor: colors.border,
  },
  msgText: {
    ...typography.caption,
    color: colors.textPrimary,
  },
  countdownCard: {
    backgroundColor: colors.safetyLowBg,
    borderColor: colors.sosEmergency,
    borderWidth: 2,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  countdownNum: {
    fontSize: 44,
    fontWeight: '900',
    color: colors.sosEmergency,
  },
  countdownText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.sosEmergency,
    marginBottom: spacing.md,
  },
  cancelBtn: {
    backgroundColor: '#FFFFFF',
    borderColor: colors.sosEmergency,
    borderWidth: 2,
    borderRadius: spacing.radiusMd,
    paddingHorizontal: spacing.xl,
    minHeight: spacing.minTouchTarget,
    justifyContent: 'center',
  },
  cancelBtnText: {
    ...typography.bodyMedium,
    color: colors.sosEmergency,
  },
  triggerBtn: {
    minHeight: 52,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.md,
  },
  testBtn: {
    backgroundColor: colors.navy,
  },
  liveBtn: {
    backgroundColor: colors.sosEmergency,
  },
  triggerBtnText: {
    ...typography.h3,
    color: '#FFFFFF',
  },
  sendingBox: {
    padding: spacing.md,
    alignItems: 'center',
  },
  sendingText: {
    ...typography.bodyMedium,
    color: colors.textSecondary,
  },
  receiptCard: {
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
  },
  receiptOk: {
    backgroundColor: colors.pastelMint,
    borderColor: colors.teal,
  },
  receiptWarn: {
    backgroundColor: colors.goldSoft,
    borderColor: colors.gold,
  },
  receiptStatus: {
    ...typography.badge,
    color: colors.navy,
  },
  receiptMsg: {
    ...typography.body,
    color: colors.textPrimary,
    marginTop: 4,
  },
  receiptTime: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textSecondary,
    marginTop: 4,
  },
});
