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
import { MedicalIcon, PhoneIcon, ShieldAlertIcon, ShieldIcon } from '../components/AppIcons';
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

        {/* Hero SOS Circle matching 01.40.53 (3).jpeg screen 1 */}
        <View style={styles.sosCenterCard}>
          <View style={styles.sosHalo}>
            <TouchableOpacity
              style={styles.sosMainBtn}
              onPress={() => navigation.navigate('SosPreviewConfirm')}
              activeOpacity={0.85}
            >
              <ShieldAlertIcon size={24} color="#FFFFFF" />
              <Text style={styles.sosMainTitle}>SOS</Text>
              <Text style={styles.sosMainSub}>PREVIEW & CONFIRM</Text>
            </TouchableOpacity>
          </View>
          <Text style={styles.sosHelperText}>
            Opens 5s cancelable preview before alerting your trusted contacts.
          </Text>
        </View>

        {/* Quick Dial Cards: Call 1091 & Medical 112 */}
        <View style={styles.quickDialRow}>
          <TouchableOpacity style={styles.dialTile} onPress={() => handleCall('1091')}>
            <View style={[styles.dialIconWell, { backgroundColor: colors.pastelBlue }]}>
              <ShieldIcon size={20} color={colors.navy} />
            </View>
            <Text style={styles.dialTitle}>Call 1091</Text>
            <Text style={styles.dialSub}>Women Helpline</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.dialTile} onPress={() => handleCall('112')}>
            <View style={[styles.dialIconWell, { backgroundColor: colors.safetyLowBg }]}>
              <MedicalIcon size={20} color={colors.safetyLow} />
            </View>
            <Text style={styles.dialTitle}>Call 112</Text>
            <Text style={styles.dialSub}>Police / Medical ER</Text>
          </TouchableOpacity>
        </View>

        {/* Trusted Contacts Section + Avatar Network Strip */}
        <View style={styles.sectionHeader}>
          <Text style={styles.sectionTitle}>Trusted Contacts ({contacts.length})</Text>
          <TouchableOpacity onPress={() => setShowAddForm((v) => !v)}>
            <Text style={styles.addLink}>{showAddForm ? 'Cancel' : '+ Add Contact'}</Text>
          </TouchableOpacity>
        </View>

        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.avatarStrip}
        >
          {contacts.map((c) => (
            <TouchableOpacity
              key={`avatar_${c.id}`}
              style={styles.avatarItem}
              onPress={() => handleCall(c.phone)}
            >
              <View style={styles.avatarRing}>
                <Text style={styles.avatarRingText}>{c.name.slice(0, 1).toUpperCase()}</Text>
              </View>
              <Text style={styles.avatarName} numberOfLines={1}>
                {c.name.split(' ')[0]}
              </Text>
            </TouchableOpacity>
          ))}
        </ScrollView>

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
                <PhoneIcon size={16} color={colors.tealDark} />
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
    paddingBottom: 100,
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
  sosCenterCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.lg,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  sosHalo: {
    width: 146,
    height: 146,
    borderRadius: 73,
    backgroundColor: colors.sosHaloOuter,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sosMainBtn: {
    width: 118,
    height: 118,
    borderRadius: 59,
    backgroundColor: colors.sosEmergency,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: colors.sosEmergency,
    shadowOpacity: 0.3,
    shadowRadius: 10,
    elevation: 6,
  },
  sosMainTitle: {
    color: '#FFFFFF',
    fontSize: 22,
    fontWeight: '900',
    letterSpacing: 1,
    marginTop: 2,
  },
  sosMainSub: {
    color: '#FEE2E2',
    fontSize: 8,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  sosHelperText: {
    ...typography.caption,
    color: colors.textSecondary,
    textAlign: 'center',
    marginTop: spacing.sm,
  },
  quickDialRow: {
    flexDirection: 'row',
    gap: 10,
    marginBottom: spacing.lg,
  },
  dialTile: {
    flex: 1,
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
  },
  dialIconWell: {
    width: 40,
    height: 40,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
  },
  dialTitle: {
    ...typography.h3,
    color: colors.navy,
  },
  dialSub: {
    ...typography.caption,
    color: colors.textMuted,
  },
  avatarStrip: {
    gap: 14,
    paddingVertical: spacing.sm,
  },
  avatarItem: {
    alignItems: 'center',
    width: 58,
  },
  avatarRing: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: colors.pastelBlue,
    borderWidth: 2,
    borderColor: colors.teal,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarRingText: {
    ...typography.h3,
    color: colors.navy,
  },
  avatarName: {
    ...typography.caption,
    fontSize: 11,
    color: colors.navy,
    fontWeight: '600',
    marginTop: 4,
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
