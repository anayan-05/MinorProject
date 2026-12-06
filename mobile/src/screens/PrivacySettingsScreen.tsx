import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  TextInput,
  Switch,
  Alert,
} from 'react-native';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/apiClient';
import { LockIcon, ServerIcon, ShieldIcon, SlidersIcon } from '../components/AppIcons';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

/**
 * Privacy, Backend & QA Simulation Settings Screen
 * Layout grouped cleanly per Screenshot 183908.png screen 3
 */
export const PrivacySettingsScreen: React.FC = () => {
  const {
    isMockMode,
    setMockMode,
    backendUrl,
    setBackendUrl,
    qaFlags,
    toggleQaFlag,
    fetchRouteAlternatives,
  } = useApp();

  const [urlInput, setUrlInput] = useState<string>(backendUrl);
  const [healthStatus, setHealthStatus] = useState<string | null>(null);

  const handleSaveUrl = () => {
    setBackendUrl(urlInput.trim());
    Alert.alert('Backend URL Saved', `Set to: ${urlInput.trim()}`);
  };

  const handleTestHealth = async () => {
    setHealthStatus('Probing /api/v1/health...');
    try {
      const res = await apiClient.getHealth();
      setHealthStatus(`[${res.status.toUpperCase()}] ${res.service} (is_mock: ${res.is_mock})`);
    } catch (err) {
      setHealthStatus(`Error: ${(err as Error).message}`);
    }
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
        {/* Profile / Engine Summary Header matching 01.40.53 (3).jpeg screen 3 */}
        <View style={styles.profileCard}>
          <View style={styles.profileAvatar}>
            <ShieldIcon size={24} color={colors.navy} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.screenTitle}>PathPilot Traveller</Text>
            <Text style={styles.profileSub}>
              Kolkata Companion • {isMockMode ? 'Mock Mode' : 'Live Local Backend'}
            </Text>
          </View>
          <View style={[styles.modeBadge, !isMockMode && styles.modeBadgeLive]}>
            <Text style={[styles.modeBadgeText, !isMockMode && styles.modeBadgeTextLive]}>
              {isMockMode ? 'MOCK' : 'LIVE'}
            </Text>
          </View>
        </View>

        {/* BACKEND & USB DEBUGGING */}
        <Text style={styles.groupHeader}>BACKEND & USB DEBUGGING</Text>
        <View style={styles.card}>
          <View style={styles.row}>
            <View style={[styles.rowIconWell, { backgroundColor: colors.pastelBlue }]}>
              <ServerIcon size={17} color={colors.pastelBlueText} />
            </View>
            <View style={{ flex: 1, marginRight: 12 }}>
              <Text style={styles.itemTitle}>Synthetic Mock Mode (is_mock: true)</Text>
              <Text style={styles.itemSub}>
                Uses Kolkata OSM & contract fixtures when local FastAPI server is offline.
              </Text>
            </View>
            <Switch
              value={isMockMode}
              onValueChange={setMockMode}
              trackColor={{ false: colors.borderStrong, true: colors.teal }}
              thumbColor="#FFFFFF"
            />
          </View>

          <View style={styles.divider} />

          <View style={styles.rowHeaderWrap}>
            <View style={[styles.rowIconWell, { backgroundColor: colors.pastelMint }]}>
              <SlidersIcon size={17} color={colors.tealDark} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.itemTitle}>Local Backend Endpoint</Text>
              <Text style={styles.itemSub}>
                Over USB debugging run: adb reverse tcp:8000 tcp:8000
              </Text>
            </View>
          </View>
          <TextInput
            style={styles.input}
            value={urlInput}
            onChangeText={setUrlInput}
            autoCapitalize="none"
            autoCorrect={false}
          />
          <View style={styles.btnRow}>
            <TouchableOpacity style={styles.primaryBtn} onPress={handleSaveUrl}>
              <Text style={styles.primaryBtnText}>Save URL</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.secondaryBtn} onPress={handleTestHealth}>
              <Text style={styles.secondaryBtnText}>Probe Health</Text>
            </TouchableOpacity>
          </View>
          {healthStatus && <Text style={styles.healthText}>{healthStatus}</Text>}
        </View>

        {/* QA EDGE-CASE SIMULATOR (Handbook Section 14) */}
        <Text style={styles.groupHeader}>DEVICE QA & FAILURE STATE SIMULATOR</Text>
        <View style={styles.card}>
          <QaToggle
            title="Simulate Location Permission Denied"
            value={qaFlags.simulateLocationDenied}
            onChange={(v) => toggleQaFlag('simulateLocationDenied', v)}
          />
          <View style={styles.divider} />
          <QaToggle
            title="Simulate GPS Provider Off"
            value={qaFlags.simulateGpsOff}
            onChange={(v) => toggleQaFlag('simulateGpsOff', v)}
          />
          <View style={styles.divider} />
          <QaToggle
            title="Simulate Offline / No Network"
            value={qaFlags.simulateOffline}
            onChange={(v) => toggleQaFlag('simulateOffline', v)}
          />
          <View style={styles.divider} />
          <QaToggle
            title="Simulate Backend API Failure (503)"
            value={qaFlags.simulateApiError}
            onChange={(v) => toggleQaFlag('simulateApiError', v)}
          />
          <View style={styles.divider} />
          <QaToggle
            title="Simulate No Route Found"
            value={qaFlags.simulateNoRoute}
            onChange={(v) => toggleQaFlag('simulateNoRoute', v)}
          />
          <View style={styles.divider} />
          <QaToggle
            title="Simulate Stale Geospatial Data"
            value={qaFlags.simulateStaleData}
            onChange={(v) => toggleQaFlag('simulateStaleData', v)}
          />
          <View style={styles.divider} />
          <QaToggle
            title="Simulate Microphone Permission Denied"
            value={qaFlags.simulateMicDenied}
            onChange={(v) => toggleQaFlag('simulateMicDenied', v)}
          />

          <TouchableOpacity
            style={[styles.primaryBtn, { marginTop: spacing.md }]}
            onPress={fetchRouteAlternatives}
          >
            <Text style={styles.primaryBtnText}>Re-run Route Query with Active Flags</Text>
          </TouchableOpacity>
        </View>

        {/* PRIVACY & ATTRIBUTION */}
        <Text style={styles.groupHeader}>PRIVACY & ATTRIBUTION</Text>
        <View style={styles.card}>
          <View style={styles.privacyHeaderRow}>
            <View style={[styles.rowIconWell, { backgroundColor: colors.tealLight }]}>
              <LockIcon size={17} color={colors.tealDark} />
            </View>
            <Text style={styles.itemTitle}>Safety & Privacy Guarantees</Text>
          </View>
          <Text style={styles.privacyLine}>
            • Zero covert audio recording; RAM buffers are zeroed immediately after inference.
          </Text>
          <Text style={styles.privacyLine}>
            • Audio cue detection never triggers SOS automatically.
          </Text>
          <Text style={styles.privacyLine}>
            • Road & POI data © OpenStreetMap contributors (ODbL); VIIRS NASA Earthdata ~450-500 m.
          </Text>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
};

const QaToggle: React.FC<{
  title: string;
  value: boolean;
  onChange: (val: boolean) => void;
}> = ({ title, value, onChange }) => (
  <View style={styles.row}>
    <Text style={[styles.itemTitle, { flex: 1, marginRight: 8 }]}>{title}</Text>
    <Switch
      value={value}
      onValueChange={onChange}
      trackColor={{ false: colors.borderStrong, true: colors.gold }}
      thumbColor="#FFFFFF"
    />
  </View>
);

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    padding: spacing.lg,
    paddingBottom: 100,
  },
  profileCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  profileAvatar: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: colors.pastelBlue,
    alignItems: 'center',
    justifyContent: 'center',
  },
  profileSub: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  modeBadge: {
    backgroundColor: colors.goldSoft,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
  },
  modeBadgeLive: {
    backgroundColor: colors.tealLight,
  },
  modeBadgeText: {
    ...typography.badge,
    color: '#92400E',
  },
  modeBadgeTextLive: {
    color: colors.tealDark,
  },
  rowIconWell: {
    width: 34,
    height: 34,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 10,
  },
  rowHeaderWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 4,
  },
  privacyHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: spacing.sm,
  },
  screenTitle: {
    ...typography.h3,
    color: colors.navy,
  },
  groupHeader: {
    ...typography.badge,
    color: colors.textMuted,
    marginTop: spacing.sm,
    marginBottom: spacing.xs,
    letterSpacing: 0.7,
  },
  card: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  divider: {
    height: 1,
    backgroundColor: colors.border,
    marginVertical: spacing.sm,
  },
  itemTitle: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  itemSub: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  input: {
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: spacing.radiusSm,
    padding: spacing.sm,
    color: colors.textPrimary,
    marginTop: spacing.sm,
  },
  btnRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: spacing.sm,
  },
  primaryBtn: {
    flex: 1,
    minHeight: 44,
    backgroundColor: colors.navy,
    borderRadius: spacing.radiusSm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primaryBtnText: {
    ...typography.caption,
    fontWeight: '700',
    color: '#FFFFFF',
  },
  secondaryBtn: {
    flex: 1,
    minHeight: 44,
    backgroundColor: colors.surfaceSubtle,
    borderRadius: spacing.radiusSm,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    alignItems: 'center',
    justifyContent: 'center',
  },
  secondaryBtnText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
  healthText: {
    ...typography.caption,
    color: colors.tealDark,
    fontWeight: '700',
    marginTop: spacing.sm,
  },
  privacyLine: {
    ...typography.caption,
    color: colors.textSecondary,
    lineHeight: 18,
    marginBottom: 4,
  },
});
