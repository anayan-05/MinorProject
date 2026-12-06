import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  Switch,
  DeviceEventEmitter,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { audioService } from '../services/audioService';
import { AudioAnalysisResponse } from '../types/api';
import { MockBanner } from '../components/MockBanner';
import { AudioAdvisoryModal } from '../components/AudioAdvisoryModal';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;

/**
 * Audio Guardian Capture Screen
 * Combines Screenshot 183040.png timer/stop pill + Debajyoti's strict privacy & advisory modal
 */
export const AudioConsentCaptureScreen: React.FC = () => {
  const navigation = useNavigation<NavigationProp>();
  const { isMockMode } = useApp();
  const [consentGranted, setConsentGranted] = useState<boolean>(false);
  const [isRecording, setIsRecording] = useState<boolean>(false);
  const [timerSeconds, setTimerSeconds] = useState<number>(0);
  const [analysisResult, setAnalysisResult] = useState<AudioAnalysisResponse | null>(null);
  const [showAdvisoryModal, setShowAdvisoryModal] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const sub = DeviceEventEmitter.addListener('PathPilotAudioStoppedByNotification', () => {
      audioService.reset();
      setIsRecording(false);
    });
    return () => {
      sub.remove();
      audioService.reset();
    };
  }, []);

  const handleToggleConsent = (val: boolean) => {
    setConsentGranted(val);
    audioService.setConsent(val);
    if (!val && isRecording) {
      handleStop();
    }
  };

  const handleStart = async () => {
    if (!consentGranted) {
      setErrorMessage('Explicit consent required before activating microphone.');
      return;
    }
    setErrorMessage(null);
    setAnalysisResult(null);
    setShowAdvisoryModal(false);
    setTimerSeconds(0);

    try {
      setIsRecording(true);
      await audioService.startRecording({
        onTick: (sec) => setTimerSeconds(sec),
        onAnalysisComplete: (res) => {
          setIsRecording(false);
          setAnalysisResult(res);
          if (res.detected_cues.length > 0) {
            setShowAdvisoryModal(true);
          }
        },
        onError: (err) => {
          setIsRecording(false);
          setErrorMessage(err);
        },
      });
    } catch (err) {
      setIsRecording(false);
      setErrorMessage((err as Error).message);
    }
  };

  const handleStop = async () => {
    setIsRecording(false);
    try {
      const res = await audioService.stopRecording();
      if (res) {
        setAnalysisResult(res);
        if (res.detected_cues.length > 0) {
          setShowAdvisoryModal(true);
        }
      }
    } catch (err) {
      setErrorMessage((err as Error).message);
    }
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <MockBanner
        isMock={analysisResult ? Boolean(analysisResult.is_mock) : isMockMode}
        message={
          analysisResult?.is_mock && !isMockMode && analysisResult?.warnings?.[0]
            ? analysisResult.warnings[0]
            : undefined
        }
      />
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.header}>
          <Text style={styles.title}>Audio Guardian</Text>
          <Text style={styles.subtitle}>
            Optional, visible acoustic cue check (16kHz volatile RAM buffer • zero disk retention).
          </Text>
        </View>

        {/* Strict Safety Guardrail */}
        <View style={styles.guardrailCard}>
          <Text style={styles.guardrailTitle}>PRIVACY & SAFETY INVARIANTS</Text>
          <Text style={styles.guardrailText}>
            • Strictly user-started, visible notification active, stoppable anytime.
            {'\n'}• Ephemeral RAM buffer (~94 KB for 3s) zeroed immediately after analysis.
            {'\n'}• Detects sound cues only — NEVER predicts assault or triggers SOS automatically.
          </Text>
        </View>

        {/* Consent Toggle */}
        <View style={styles.consentCard}>
          <View style={{ flex: 1, marginRight: 12 }}>
            <Text style={styles.consentTitle}>Consent for This Session</Text>
            <Text style={styles.consentSub}>
              Allow temporary microphone capture while monitoring is active.
            </Text>
          </View>
          <Switch
            value={consentGranted}
            onValueChange={handleToggleConsent}
            trackColor={{ false: colors.borderStrong, true: colors.teal }}
            thumbColor="#FFFFFF"
          />
        </View>

        {/* Timer & Capture Ring Console (inspired by Screenshot 183040.png) */}
        <View style={styles.consoleCard}>
          <View style={styles.ringOuter}>
            <View style={[styles.ringInner, isRecording && styles.ringActive]}>
              <Text style={styles.ringTimer}>{timerSeconds}s</Text>
              <Text style={styles.ringLimit}>/ 5s window</Text>
            </View>
          </View>

          <Text style={styles.statusLabel}>
            {isRecording
              ? 'LISTENING IN VOLATILE RAM (NOTIFICATION ACTIVE)'
              : 'STATUS: IDLE'}
          </Text>

          {!isRecording ? (
            <TouchableOpacity
              style={[styles.startBtn, !consentGranted && styles.disabledBtn]}
              onPress={handleStart}
              disabled={!consentGranted}
            >
              <Text style={styles.btnText}>Start Visible Audio Check</Text>
            </TouchableOpacity>
          ) : (
            <TouchableOpacity style={styles.stopPillBtn} onPress={handleStop}>
              <Text style={styles.stopPillText}>◉ STOP & ANALYSE</Text>
            </TouchableOpacity>
          )}

          {errorMessage && <Text style={styles.errorText}>{errorMessage}</Text>}
        </View>

        {/* Result Summary */}
        {analysisResult && (
          <View style={styles.resultCard}>
            <Text style={styles.resultHeader}>
              Acoustic Classification ({analysisResult.model_version})
            </Text>
            {analysisResult.detected_cues.length > 0 ? (
              analysisResult.detected_cues.map((c, idx) => (
                <View key={idx} style={styles.cueBox}>
                  <Text style={styles.cueTitle}>
                    {c.cue.replace(/_/g, ' ').toUpperCase()}
                  </Text>
                  <Text style={styles.cueMeta}>
                    Confidence: {Math.round(c.confidence * 100)}% • Window: {c.time_offsets[0]}s–
                    {c.time_offsets[1]}s
                  </Text>
                </View>
              ))
            ) : (
              <Text style={styles.ambientText}>
                Normal ambient background — no acute acoustic cues detected.
              </Text>
            )}

            <Text style={styles.confirmMeta}>
              requires_user_confirmation: {String(analysisResult.requires_user_confirmation)}
            </Text>
          </View>
        )}
      </ScrollView>

      <AudioAdvisoryModal
        visible={showAdvisoryModal}
        analysis={analysisResult}
        onDismissSafe={() => setShowAdvisoryModal(false)}
        onViewEmergency={() => {
          setShowAdvisoryModal(false);
          navigation.navigate('EmergencyResources');
        }}
        onOpenSos={() => {
          setShowAdvisoryModal(false);
          navigation.navigate('SosPreviewConfirm');
        }}
      />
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
  guardrailCard: {
    backgroundColor: colors.pastelPeach,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    marginBottom: spacing.md,
  },
  guardrailTitle: {
    ...typography.badge,
    color: colors.pastelPeachText,
    marginBottom: 4,
  },
  guardrailText: {
    ...typography.caption,
    color: '#7C2D12',
    lineHeight: 17,
  },
  consentCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    padding: spacing.md,
    borderRadius: spacing.radiusMd,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  consentTitle: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  consentSub: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  consoleCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.xl,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  ringOuter: {
    width: 132,
    height: 132,
    borderRadius: 66,
    backgroundColor: colors.pastelBlue,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.md,
  },
  ringInner: {
    width: 106,
    height: 106,
    borderRadius: 53,
    backgroundColor: colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 4,
    borderColor: colors.teal,
  },
  ringActive: {
    borderColor: colors.sosEmergency,
  },
  ringTimer: {
    ...typography.hero,
    color: colors.navy,
  },
  ringLimit: {
    ...typography.caption,
    fontSize: 10,
    color: colors.textMuted,
  },
  statusLabel: {
    ...typography.badge,
    color: colors.textSecondary,
    marginBottom: spacing.md,
    textAlign: 'center',
  },
  startBtn: {
    width: '100%',
    minHeight: spacing.minTouchTarget,
    backgroundColor: colors.navy,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
  },
  disabledBtn: {
    backgroundColor: colors.borderStrong,
  },
  btnText: {
    ...typography.bodyMedium,
    color: '#FFFFFF',
  },
  stopPillBtn: {
    width: '100%',
    minHeight: spacing.minTouchTarget,
    backgroundColor: colors.pastelPeach,
    borderWidth: 1.5,
    borderColor: colors.sosEmergency,
    borderRadius: spacing.radiusPill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stopPillText: {
    ...typography.bodyMedium,
    color: colors.sosEmergency,
  },
  errorText: {
    ...typography.caption,
    color: colors.safetyLow,
    marginTop: spacing.sm,
    textAlign: 'center',
  },
  resultCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
  },
  resultHeader: {
    ...typography.h3,
    color: colors.navy,
    marginBottom: spacing.sm,
  },
  cueBox: {
    backgroundColor: colors.goldSoft,
    padding: spacing.md,
    borderRadius: spacing.radiusSm,
    marginBottom: spacing.xs,
  },
  cueTitle: {
    ...typography.h3,
    color: '#92400E',
  },
  cueMeta: {
    ...typography.caption,
    color: '#78350F',
    marginTop: 2,
  },
  ambientText: {
    ...typography.body,
    color: colors.tealDark,
  },
  confirmMeta: {
    ...typography.caption,
    color: colors.textMuted,
    marginTop: spacing.sm,
  },
});
