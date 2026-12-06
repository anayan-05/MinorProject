import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  Linking,
  TextInput,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { VERIFIED_KOLKATA_HELPLINES } from '../services/mockData';
import { sosService } from '../services/sosService';
import { EmergencyContact } from '../types/emergency';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;

/**
 * Emergency Resources & Trusted Contacts Screen
 * Inspired by Screenshot 183908.png (live GPS banner, quick emergency call cards, trusted contacts)
 */
export const EmergencyResourcesScreen: React.FC = () => {
  const navigation = useNavigation<NavigationProp>();
  const { nearbyPlaces, hasLocationPermission, gpsProviderOff } = useApp();

  const [contacts, setContacts] = useState<EmergencyContact[]>(
    sosService.getEmergencyContacts()
  );
  const [showAddForm, setShowAddForm] = useState<boolean>(false);
  const [newName, setNewName] = useState<string>('');
  const [newRelation, setNewRelation] = useState<string>('');
  const [newPhone, setNewPhone] = useState<string>('');

  const handleCall = (phone: string | null | undefined) => {
    if (!phone) return;
    const cleanNumber = phone.replace(/[^0-9+]/g, '');
    Linking.openURL(`tel:${cleanNumber}`);
  };

  const handleAddContact = () => {
    if (!newName.trim() || !newPhone.trim()) return;
    const updated = sosService.addEmergencyContact({
      name: newName.trim(),
      relation: newRelation.trim() || 'Trusted Contact',
      phone: newPhone.trim(),
      isPrimary: false,
    });
    setContacts(updated);
    setNewName('');
    setNewRelation('');
    setNewPhone('');
    setShowAddForm(false);
  };

  const emergencyPlaces = nearbyPlaces.filter(
    (p) => p.category === 'police' || p.category === 'hospital' || p.category === 'pharmacy'
  );

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.content}>
        {/* Status Banner matching Screenshot 183908.png */}
        <View style={styles.liveBanner}>
          <View style={styles.liveDotRow}>
            <View
              style={[
                styles.liveDot,
                (!hasLocationPermission || gpsProviderOff) && styles.liveDotWarn,
              ]}
            />
            <Text style={styles.liveLabel}>
              {hasLocationPermission && !gpsProviderOff
                ? 'GPS TRACKING READY'
                : 'MANUAL ORIGIN FALLBACK'}
            </Text>
          </View>
          <Text style={styles.liveTag}>KOLKATA</Text>
        </View>

        {/* Quick SOS Preview & Confirm Launcher */}
        <TouchableOpacity
          style={styles.sosBannerBtn}
          onPress={() => navigation.navigate('SosPreviewConfirm')}
        >
          <View style={styles.sosCircleMini}>
            <Text style={styles.sosCircleText}>SOS</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.sosBannerTitle}>Open SOS Preview & Confirm</Text>
            <Text style={styles.sosBannerSub}>
              Preview message, 5s cancelable countdown & test mode
            </Text>
          </View>
          <Text style={styles.sosArrow}>›</Text>
        </TouchableOpacity>

        {/* Quick Dial Cards (183908.png screen 1: Call 1091 & Medical 112) */}
        <View style={styles.quickDialRow}>
          <TouchableOpacity style={styles.dialTile} onPress={() => handleCall('1091')}>
            <Text style={styles.dialIcon}>🛡</Text>
            <Text style={styles.dialTitle}>Call 1091</Text>
            <Text style={styles.dialSub}>Women Helpline</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.dialTile} onPress={() => handleCall('112')}>
            <Text style={styles.dialIcon}>🏥</Text>
            <Text style={styles.dialTitle}>Call 112</Text>
            <Text style={styles.dialSub}>Police / Medical ER</Text>
          </TouchableOpacity>
        </View>

        {/* Trusted Contacts Section (183908.png screen 2) */}
        <View style={styles.sectionHeader}>
          <Text style={styles.sectionTitle}>Trusted Contacts ({contacts.length})</Text>
          <TouchableOpacity onPress={() => setShowAddForm((v) => !v)}>
            <Text style={styles.addLink}>{showAddForm ? 'Cancel' : '+ Add Contact'}</Text>
          </TouchableOpacity>
        </View>

        {showAddForm && (
          <View style={styles.addFormCard}>
            <TextInput
              style={styles.input}
              placeholder="Contact Name"
              placeholderTextColor={colors.textMuted}
              value={newName}
              onChangeText={setNewName}
            />
            <TextInput
              style={styles.input}
              placeholder="Relation (e.g. Sister, Friend)"
              placeholderTextColor={colors.textMuted}
              value={newRelation}
              onChangeText={setNewRelation}
            />
            <TextInput
              style={styles.input}
              placeholder="Phone (+91 ...)"
              placeholderTextColor={colors.textMuted}
              keyboardType="phone-pad"
              value={newPhone}
              onChangeText={setNewPhone}
            />
            <TouchableOpacity style={styles.saveContactBtn} onPress={handleAddContact}>
              <Text style={styles.saveContactText}>Save Trusted Contact</Text>
            </TouchableOpacity>
          </View>
        )}

        <View style={styles.cardList}>
          {contacts.map((c) => (
            <View key={c.id} style={styles.contactCard}>
              <View style={styles.avatarCircle}>
                <Text style={styles.avatarInitial}>{c.name.slice(0, 1).toUpperCase()}</Text>
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.contactName}>{c.name}</Text>
                <Text style={styles.contactMeta}>
                  {c.relation} • {c.phone}
                </Text>
              </View>
              <TouchableOpacity
                style={styles.callIconBtn}
                onPress={() => handleCall(c.phone)}
              >
                <Text style={styles.callIconText}>📞</Text>
              </TouchableOpacity>
            </View>
          ))}
        </View>

        {/* Official Verified Helplines */}
        <Text style={styles.sectionTitle}>Verified Kolkata Helplines</Text>
        <View style={styles.cardList}>
          {VERIFIED_KOLKATA_HELPLINES.map((hl) => (
            <View key={hl.id} style={styles.helplineCard}>
              <View style={{ flex: 1, marginRight: 8 }}>
                <Text style={styles.hlTitle}>{hl.title}</Text>
                <Text style={styles.hlOrg}>
                  {hl.organization} • {hl.availableHours}
                </Text>
                <Text style={styles.hlSource}>Source: {hl.verificationSource}</Text>
              </View>
              <TouchableOpacity
                style={styles.hlCallBtn}
                onPress={() => handleCall(hl.phone)}
              >
                <Text style={styles.hlCallNum}>{hl.phone}</Text>
              </TouchableOpacity>
            </View>
          ))}
        </View>

        {/* Nearby Real OSM Facilities */}
        <Text style={styles.sectionTitle}>
          Nearby Mapped Facilities ({emergencyPlaces.length})
        </Text>
        <View style={styles.cardList}>
          {emergencyPlaces.map((place) => (
            <View key={place.id} style={styles.placeCard}>
              <View style={{ flex: 1 }}>
                <Text style={styles.placeName}>{place.name}</Text>
                <Text style={styles.placeAddress}>
                  {place.address || place.osm_id} • {place.distance_meters} m
                </Text>
                <Text style={styles.placeSchedule}>
                  OSM Hours: {place.opening_hours_raw || 'unknown'} (
                  {place.opening_status})
                </Text>
              </View>
              {place.contact_phone && (
                <TouchableOpacity
                  style={styles.placeCallBtn}
                  onPress={() => handleCall(place.contact_phone)}
                >
                  <Text style={styles.placeCallText}>Call</Text>
                </TouchableOpacity>
              )}
            </View>
          ))}
        </View>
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
  liveBanner: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: colors.tealLight,
    borderRadius: spacing.radiusPill,
    paddingHorizontal: spacing.md,
    paddingVertical: 8,
    marginBottom: spacing.md,
  },
  liveDotRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  liveDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: colors.tealDark,
  },
  liveDotWarn: {
    backgroundColor: colors.gold,
  },
  liveLabel: {
    ...typography.badge,
    color: colors.tealDark,
  },
  liveTag: {
    ...typography.badge,
    color: colors.navy,
  },
  sosBannerBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.sosEmergency,
    borderRadius: spacing.radiusLg,
    padding: spacing.md,
    gap: 12,
    marginBottom: spacing.md,
  },
  sosCircleMini: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: '#FFFFFF',
    alignItems: 'center',
    justifyContent: 'center',
  },
  sosCircleText: {
    ...typography.bodyMedium,
    color: colors.sosEmergency,
    fontWeight: '900',
  },
  sosBannerTitle: {
    ...typography.h3,
    color: '#FFFFFF',
  },
  sosBannerSub: {
    ...typography.caption,
    color: '#FEE2E2',
  },
  sosArrow: {
    color: '#FFFFFF',
    fontSize: 22,
    fontWeight: '700',
  },
  quickDialRow: {
    flexDirection: 'row',
    gap: 10,
    marginBottom: spacing.lg,
  },
  dialTile: {
    flex: 1,
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
  },
  dialIcon: {
    fontSize: 22,
    marginBottom: 4,
  },
  dialTitle: {
    ...typography.h3,
    color: colors.navy,
  },
  dialSub: {
    ...typography.caption,
    color: colors.textMuted,
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: spacing.sm,
    marginBottom: spacing.xs,
  },
  sectionTitle: {
    ...typography.h3,
    color: colors.navy,
    marginTop: spacing.md,
    marginBottom: spacing.xs,
  },
  addLink: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.tealDark,
  },
  addFormCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.sm,
  },
  input: {
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: spacing.radiusSm,
    padding: spacing.sm,
    marginBottom: spacing.xs,
    color: colors.textPrimary,
  },
  saveContactBtn: {
    backgroundColor: colors.navy,
    minHeight: 44,
    borderRadius: spacing.radiusSm,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 4,
  },
  saveContactText: {
    ...typography.caption,
    fontWeight: '700',
    color: '#FFFFFF',
  },
  cardList: {
    gap: 8,
  },
  contactCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    gap: 12,
  },
  avatarCircle: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: colors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarInitial: {
    ...typography.h3,
    color: colors.navy,
  },
  contactName: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  contactMeta: {
    ...typography.caption,
    color: colors.textSecondary,
  },
  callIconBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: colors.tealLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  callIconText: {
    fontSize: 16,
  },
  helplineCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  hlTitle: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  hlOrg: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  hlSource: {
    ...typography.caption,
    fontSize: 10,
    color: colors.tealDark,
    marginTop: 2,
  },
  hlCallBtn: {
    backgroundColor: colors.tealLight,
    borderRadius: spacing.radiusSm,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  hlCallNum: {
    ...typography.bodyMedium,
    color: colors.tealDark,
  },
  placeCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  placeName: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  placeAddress: {
    ...typography.caption,
    color: colors.textSecondary,
    marginTop: 2,
  },
  placeSchedule: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
    marginTop: 2,
  },
  placeCallBtn: {
    backgroundColor: colors.primaryLight,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: spacing.radiusSm,
    marginLeft: 8,
  },
  placeCallText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
});
