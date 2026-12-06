import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  SafeAreaView,
  Switch,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { KOLKATA_LANDMARKS } from '../services/mockData';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;

export const OnboardingPermissionsScreen: React.FC = () => {
  const navigation = useNavigation<NavigationProp>();
  const { requestLocationPermission, setOrigin } = useApp();
  const [gpsEnabled, setGpsEnabled] = useState<boolean>(true);
  const [audioConsentAllowed, setAudioConsentAllowed] = useState<boolean>(false);

  const handleGetStarted = async () => {
    if (gpsEnabled) {
      const granted = await requestLocationPermission();
      if (!granted) {
        setOrigin(
          `${KOLKATA_LANDMARKS[0].name} (Manual Fallback)`,
          KOLKATA_LANDMARKS[0].coordinate,
          true
        );
      }
    } else {
      setOrigin(
        `${KOLKATA_LANDMARKS[0].name} (Manual Origin)`,
        KOLKATA_LANDMARKS[0].coordinate,
        true
      );
    }
    navigation.replace('MainTabs');
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.content}>
        {/* Top Brand Header (183905.png screen 1) */}
        <View style={styles.topRow}>
          <View style={styles.brandRow}>
            <View style={styles.logoMark}>
              <Text style={styles.logoMarkText}>P</Text>
            </View>
            <Text style={styles.brandName}>PATHPILOT</Text>
          </View>
          <View style={styles.cityPill}>
            <Text style={styles.cityPillText}>Kolkata Beta</Text>
          </View>
        </View>

        {/* Hero Illustration Card (inspired by 183905.png) */}
        <View style={styles.heroCard}>
          <Svg width="180" height="140" viewBox="0 0 180 140">
            <Rect x="15" y="10" width="150" height="120" rx="22" fill="#0B2545" />
            <Circle cx="90" cy="70" r="46" fill="#0D9488" opacity="0.24" />
            <Circle cx="90" cy="70" r="32" fill="#0D9488" opacity="0.4" />
            <Path
              d="M90 36 L116 47 V70 C116 88 104 102 90 108 C76 102 64 88 64 70 V47 Z"
              fill="#FFFFFF"
            />
            <Circle cx="90" cy="68" r="9" fill="#0B2545" />
          </Svg>
          <View style={styles.heroBadge}>
            <Text style={styles.heroBadgeText}>Explainable Safety Companion</Text>
          </View>
        </View>

        <Text style={styles.headline}>Travel Safely & Confidently</Text>
        <Text style={styles.subhead}>
          Compare distinct Kolkata routes with OSM amenity hours, satellite context, and local
          review perceptions — never opaque claims or covert tracking.
        </Text>

        {/* Permission Controls */}
        <View style={styles.card}>
          <View style={styles.permRow}>
            <View style={styles.permInfo}>
              <Text style={styles.permTitle}>GPS Location Access</Text>
              <Text style={styles.permDesc}>
                Optional. Decline anytime to pick a manual Kolkata origin instead.
              </Text>
            </View>
            <Switch
              value={gpsEnabled}
              onValueChange={setGpsEnabled}
              trackColor={{ false: colors.borderStrong, true: colors.teal }}
              thumbColor="#FFFFFF"
            />
          </View>

          <View style={styles.divider} />

          <View style={styles.permRow}>
            <View style={styles.permInfo}>
              <Text style={styles.permTitle}>Audio Guardian (Optional)</Text>
              <Text style={styles.permDesc}>
                User-started, visible notification, RAM-only. Audio alone never triggers SOS.
              </Text>
            </View>
            <Switch
              value={audioConsentAllowed}
              onValueChange={setAudioConsentAllowed}
              trackColor={{ false: colors.borderStrong, true: colors.teal }}
              thumbColor="#FFFFFF"
            />
          </View>
        </View>

        {/* Truthfulness Disclaimer */}
        <View style={styles.truthCard}>
          <Text style={styles.truthText}>
            • PathPilot provides evidence estimates, not safety guarantees.
            {'\n'}• Missing OSM hours are shown as unknown, never assumed open/closed.
          </Text>
        </View>

        {/* Primary Deep Navy CTA */}
        <TouchableOpacity style={styles.ctaButton} onPress={handleGetStarted}>
          <Text style={styles.ctaText}>Get Started</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={styles.secondaryLink}
          onPress={() => {
            setOrigin(
              `${KOLKATA_LANDMARKS[0].name} (Manual Origin)`,
              KOLKATA_LANDMARKS[0].coordinate,
              true
            );
            navigation.replace('MainTabs');
          }}
        >
          <Text style={styles.secondaryLinkText}>Continue with Manual Origin Only</Text>
        </TouchableOpacity>
      </ScrollView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.surface,
  },
  content: {
    padding: spacing.xl,
    paddingBottom: 40,
  },
  topRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.lg,
  },
  brandRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  logoMark: {
    width: 30,
    height: 30,
    borderRadius: 9,
    backgroundColor: colors.navy,
    alignItems: 'center',
    justifyContent: 'center',
  },
  logoMarkText: {
    color: '#FFFFFF',
    fontWeight: '800',
    fontSize: 16,
  },
  brandName: {
    ...typography.h3,
    color: colors.navy,
    letterSpacing: 1,
  },
  cityPill: {
    backgroundColor: colors.tealLight,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
  },
  cityPillText: {
    ...typography.badge,
    color: colors.tealDark,
  },
  heroCard: {
    backgroundColor: colors.background,
    borderRadius: spacing.radiusLg,
    paddingVertical: spacing.lg,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.lg,
  },
  heroBadge: {
    marginTop: spacing.sm,
    backgroundColor: colors.surface,
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: spacing.radiusPill,
    borderWidth: 1,
    borderColor: colors.border,
  },
  heroBadgeText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
  headline: {
    ...typography.hero,
    color: colors.navy,
    textAlign: 'center',
  },
  subhead: {
    ...typography.body,
    color: colors.textSecondary,
    textAlign: 'center',
    marginTop: spacing.xs,
    marginBottom: spacing.lg,
  },
  card: {
    backgroundColor: colors.background,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  permRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  permInfo: {
    flex: 1,
    marginRight: spacing.md,
  },
  permTitle: {
    ...typography.bodyMedium,
    color: colors.textPrimary,
  },
  permDesc: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  divider: {
    height: 1,
    backgroundColor: colors.border,
    marginVertical: spacing.sm,
  },
  truthCard: {
    backgroundColor: colors.warmCream,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: '#FDE68A',
    marginBottom: spacing.lg,
  },
  truthText: {
    ...typography.caption,
    color: '#78350F',
    lineHeight: 18,
  },
  ctaButton: {
    backgroundColor: colors.navy,
    minHeight: 52,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: colors.navy,
    shadowOpacity: 0.2,
    shadowRadius: 8,
    elevation: 4,
  },
  ctaText: {
    ...typography.h3,
    color: colors.textInverse,
  },
  secondaryLink: {
    minHeight: spacing.minTouchTarget,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: spacing.xs,
  },
  secondaryLinkText: {
    ...typography.bodyMedium,
    color: colors.tealDark,
  },
});
