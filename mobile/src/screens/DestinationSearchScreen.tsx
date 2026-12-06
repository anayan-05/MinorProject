import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  TextInput,
  SafeAreaView,
  Alert,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { RootStackParamList } from '../navigation/types';
import { useApp } from '../context/AppContext';
import { KOLKATA_LANDMARKS } from '../services/mockData';
import { Coordinate } from '../types/api';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;

export const DestinationSearchScreen: React.FC = () => {
  const navigation = useNavigation<NavigationProp>();
  const {
    routeState,
    setOrigin,
    setDestination,
    fetchRouteAlternatives,
    refreshCurrentGpsOrigin,
  } = useApp();

  const [activeTab, setActiveTab] = useState<'origin' | 'destination'>('destination');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [customLat, setCustomLat] = useState<string>('');
  const [customLon, setCustomLon] = useState<string>('');
  const [customName, setCustomName] = useState<string>('');

  const filteredLandmarks = KOLKATA_LANDMARKS.filter((lm) =>
    lm.name.toLowerCase().includes(searchQuery.trim().toLowerCase())
  );

  const handleSelectLandmark = (landmark: { name: string; coordinate: Coordinate }) => {
    if (activeTab === 'origin') {
      setOrigin(landmark.name, landmark.coordinate, true);
      setActiveTab('destination');
    } else {
      setDestination(landmark.name, landmark.coordinate);
    }
  };

  const handleApplyCustomCoordinate = () => {
    const lat = parseFloat(customLat);
    const lon = parseFloat(customLon);

    if (Number.isNaN(lat) || Number.isNaN(lon)) {
      Alert.alert('Invalid Coordinates', 'Please enter valid numeric latitude and longitude.');
      return;
    }

    const name = customName.trim() || `Kolkata Point (${lat.toFixed(4)}, ${lon.toFixed(4)})`;
    if (activeTab === 'origin') {
      setOrigin(name, [lon, lat], true);
    } else {
      setDestination(name, [lon, lat]);
    }
    setCustomLat('');
    setCustomLon('');
    setCustomName('');
  };

  const handleSwap = () => {
    if (routeState.origin && routeState.destination) {
      const orig = routeState.origin;
      const dest = routeState.destination;
      setOrigin(dest.name, dest.coordinate, true);
      setDestination(orig.name, orig.coordinate);
    }
  };

  const handleCalculateRoutes = async () => {
    await fetchRouteAlternatives();
    navigation.navigate('RouteAlternatives');
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.content}>
        {/* Origin & Destination Card */}
        <View style={styles.journeyCard}>
          <TouchableOpacity
            style={[styles.fieldRow, activeTab === 'origin' && styles.fieldRowActive]}
            onPress={() => setActiveTab('origin')}
          >
            <View style={styles.dotOrigin} />
            <View style={styles.fieldCol}>
              <Text style={styles.fieldLabel}>
                ORIGIN {routeState.origin?.isManual ? '(MANUAL)' : '(GPS)'}
              </Text>
              <Text style={styles.fieldValue} numberOfLines={1}>
                {routeState.origin?.name || 'Select origin'}
              </Text>
            </View>
            <TouchableOpacity style={styles.gpsChip} onPress={refreshCurrentGpsOrigin}>
              <Text style={styles.gpsChipText}>Use GPS</Text>
            </TouchableOpacity>
          </TouchableOpacity>

          <TouchableOpacity style={styles.swapButton} onPress={handleSwap}>
            <Text style={styles.swapText}>⇅ Swap endpoints</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.fieldRow, activeTab === 'destination' && styles.fieldRowActive]}
            onPress={() => setActiveTab('destination')}
          >
            <View style={styles.dotDest} />
            <View style={styles.fieldCol}>
              <Text style={styles.fieldLabel}>DESTINATION</Text>
              <Text style={styles.fieldValue} numberOfLines={1}>
                {routeState.destination?.name || 'Select destination'}
              </Text>
            </View>
          </TouchableOpacity>
        </View>

        {/* Filter Input */}
        <TextInput
          style={styles.searchInput}
          placeholder={`Search Kolkata landmarks for ${activeTab}...`}
          placeholderTextColor={colors.textMuted}
          value={searchQuery}
          onChangeText={setSearchQuery}
        />

        <Text style={styles.sectionTitle}>
          Kolkata Corridors & Hubs ({activeTab.toUpperCase()})
        </Text>

        <View style={styles.landmarksList}>
          {filteredLandmarks.map((lm) => (
            <TouchableOpacity
              key={lm.location_id}
              style={styles.landmarkItem}
              onPress={() => handleSelectLandmark(lm)}
            >
              <View style={styles.landmarkPinCircle}>
                <Text style={styles.landmarkPin}>📍</Text>
              </View>
              <View style={styles.landmarkTextCol}>
                <Text style={styles.landmarkName}>{lm.name}</Text>
                <Text style={styles.landmarkCoords}>
                  {lm.location_id} • [{lm.coordinate[0].toFixed(4)}, {lm.coordinate[1].toFixed(4)}]
                </Text>
              </View>
            </TouchableOpacity>
          ))}
        </View>

        {/* Manual Coordinates Fallback */}
        <View style={styles.manualCoordBox}>
          <Text style={styles.manualCoordTitle}>Manual WGS84 Coordinates Fallback</Text>
          <TextInput
            style={styles.input}
            placeholder="Location label (e.g. Gariahat More)"
            placeholderTextColor={colors.textMuted}
            value={customName}
            onChangeText={setCustomName}
          />
          <View style={styles.coordInputsRow}>
            <TextInput
              style={[styles.input, styles.coordHalf]}
              placeholder="Lat (e.g. 22.5209)"
              placeholderTextColor={colors.textMuted}
              keyboardType="numeric"
              value={customLat}
              onChangeText={setCustomLat}
            />
            <TextInput
              style={[styles.input, styles.coordHalf]}
              placeholder="Lon (e.g. 88.3646)"
              placeholderTextColor={colors.textMuted}
              keyboardType="numeric"
              value={customLon}
              onChangeText={setCustomLon}
            />
          </View>
          <TouchableOpacity style={styles.applyCoordButton} onPress={handleApplyCustomCoordinate}>
            <Text style={styles.applyCoordText}>Set as {activeTab.toUpperCase()}</Text>
          </TouchableOpacity>
        </View>

        <TouchableOpacity style={styles.calcButton} onPress={handleCalculateRoutes}>
          <Text style={styles.calcButtonText}>Compare Alternative Routes</Text>
        </TouchableOpacity>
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
  journeyCard: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  fieldRow: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: spacing.sm,
    borderRadius: spacing.radiusMd,
  },
  fieldRowActive: {
    backgroundColor: colors.primaryLight,
    borderColor: colors.navy,
    borderWidth: 1,
  },
  dotOrigin: {
    width: 11,
    height: 11,
    borderRadius: 6,
    backgroundColor: colors.teal,
    marginRight: spacing.sm,
  },
  dotDest: {
    width: 11,
    height: 11,
    borderRadius: 3,
    backgroundColor: colors.navy,
    marginRight: spacing.sm,
  },
  fieldCol: {
    flex: 1,
  },
  fieldLabel: {
    ...typography.badge,
    fontSize: 9,
    color: colors.textMuted,
  },
  fieldValue: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  gpsChip: {
    backgroundColor: colors.tealLight,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: spacing.radiusPill,
  },
  gpsChipText: {
    ...typography.badge,
    fontSize: 10,
    color: colors.tealDark,
  },
  swapButton: {
    alignSelf: 'flex-end',
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
  },
  swapText: {
    ...typography.caption,
    color: colors.tealDark,
    fontWeight: '700',
  },
  searchInput: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusPill,
    paddingHorizontal: spacing.lg,
    paddingVertical: 12,
    borderWidth: 1,
    borderColor: colors.border,
    color: colors.textPrimary,
    marginBottom: spacing.md,
  },
  sectionTitle: {
    ...typography.badge,
    color: colors.textSecondary,
    marginBottom: spacing.sm,
  },
  landmarksList: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: 'hidden',
  },
  landmarkItem: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  landmarkPinCircle: {
    width: 34,
    height: 34,
    borderRadius: 17,
    backgroundColor: colors.background,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: spacing.md,
  },
  landmarkPin: {
    fontSize: 15,
  },
  landmarkTextCol: {
    flex: 1,
  },
  landmarkName: {
    ...typography.bodyMedium,
    color: colors.navy,
  },
  landmarkCoords: {
    ...typography.caption,
    fontSize: 11,
    color: colors.textMuted,
    marginTop: 2,
  },
  manualCoordBox: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusMd,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginTop: spacing.md,
  },
  manualCoordTitle: {
    ...typography.bodyMedium,
    color: colors.navy,
    marginBottom: spacing.sm,
  },
  input: {
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: spacing.radiusSm,
    padding: spacing.sm,
    fontSize: 13,
    color: colors.textPrimary,
    marginBottom: spacing.sm,
  },
  coordInputsRow: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  coordHalf: {
    flex: 1,
  },
  applyCoordButton: {
    backgroundColor: colors.primaryLight,
    minHeight: 42,
    borderRadius: spacing.radiusSm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  applyCoordText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.navy,
  },
  calcButton: {
    backgroundColor: colors.navy,
    minHeight: 52,
    borderRadius: spacing.radiusMd,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: spacing.lg,
  },
  calcButtonText: {
    ...typography.h3,
    color: colors.textInverse,
  },
});
