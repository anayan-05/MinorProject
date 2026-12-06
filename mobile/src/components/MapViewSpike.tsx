import React, { useMemo, useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, ScrollView } from 'react-native';
import Svg, { Polyline, Circle, Line, Rect, Text as SvgText } from 'react-native-svg';
import { Coordinate, RouteItem, AmenityPlace } from '../types/api';
import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';

/**
 * MapLibre React Native Native Spike + Interactive Kolkata Vector Map
 *
 * - Attempts safe runtime resolution of @maplibre/maplibre-react-native (native C++ SDK;
 *   not supported in Expo Go — requires native Android Gradle build).
 * - Renders an interactive light-mode Kolkata street grid & WGS84 GeoJSON polyline projection
 *   inspired by design references (Screenshot 183905.png), allowing route selection,
 *   amenity layer inspection, and offline/mock map verification without external tile keys.
 */

let MapLibreGL: any = null;
try {
  // Dynamically resolved so Jest & headless tests never fail on native bridge imports
  MapLibreGL = require('@maplibre/maplibre-react-native')?.default || null;
} catch {
  MapLibreGL = null;
}

interface MapViewSpikeProps {
  origin: Coordinate;
  destination: Coordinate;
  originName?: string;
  destinationName?: string;
  routes: RouteItem[];
  selectedRouteId: string | null;
  nearbyPlaces?: AmenityPlace[];
  onSelectRoute?: (id: string) => void;
  onRecenter?: () => void;
  height?: number;
}

const SVG_WIDTH = 340;
const SVG_HEIGHT = 210;
const PAD = 28;

export const MapViewSpike: React.FC<MapViewSpikeProps> = ({
  origin,
  destination,
  originName = 'Origin',
  destinationName = 'Destination',
  routes,
  selectedRouteId,
  nearbyPlaces = [],
  onSelectRoute,
  onRecenter,
  height = 240,
}) => {
  const [useNativeMapLibre, setUseNativeMapLibre] = useState<boolean>(false);
  const [showAmenitiesLayer, setShowAmenitiesLayer] = useState<boolean>(true);

  const selectedRoute = routes.find((r) => r.id === selectedRouteId) || routes[0];
  const mapLibreAvailable = Boolean(MapLibreGL?.MapView);

  // Project WGS84 [lon, lat] bounds into SVG canvas coordinates
  const projection = useMemo(() => {
    const allCoords: Coordinate[] = [origin, destination];
    routes.forEach((r) => r.geometry.coordinates.forEach((c) => allCoords.push(c)));

    let minLon = Math.min(...allCoords.map((c) => c[0]));
    let maxLon = Math.max(...allCoords.map((c) => c[0]));
    let minLat = Math.min(...allCoords.map((c) => c[1]));
    let maxLat = Math.max(...allCoords.map((c) => c[1]));

    const lonSpan = Math.max(0.01, maxLon - minLon);
    const latSpan = Math.max(0.01, maxLat - minLat);

    const project = ([lon, lat]: Coordinate): { x: number; y: number } => {
      const x = PAD + ((lon - minLon) / lonSpan) * (SVG_WIDTH - PAD * 2);
      const y = SVG_HEIGHT - PAD - ((lat - minLat) / latSpan) * (SVG_HEIGHT - PAD * 2);
      return { x, y };
    };

    return { project };
  }, [origin, destination, routes]);

  const origPt = projection.project(origin);
  const destPt = projection.project(destination);

  return (
    <View style={styles.container}>
      {/* Top Map Status Pill Bar */}
      <View style={styles.statusOverlay}>
        <View style={styles.sdkBadge}>
          <View style={styles.sdkDot} />
          <Text style={styles.sdkBadgeText}>
            {useNativeMapLibre && mapLibreAvailable
              ? 'MapLibre Native GL'
              : 'Kolkata WGS84 Vector Spike'}
          </Text>
        </View>
        {mapLibreAvailable && (
          <TouchableOpacity
            style={styles.toggleSdkBtn}
            onPress={() => setUseNativeMapLibre((v) => !v)}
          >
            <Text style={styles.toggleSdkText}>
              {useNativeMapLibre ? 'Vector Canvas' : 'Native GL'}
            </Text>
          </TouchableOpacity>
        )}
      </View>

      {/* Map Canvas */}
      <View style={[styles.canvas, { height }]}>
        {useNativeMapLibre && mapLibreAvailable ? (
          <MapLibreGL.MapView
            style={StyleSheet.absoluteFillObject}
            styleURL="https://demotiles.maplibre.org/style.json"
          >
            <MapLibreGL.Camera zoomLevel={12} centerCoordinate={origin} />
          </MapLibreGL.MapView>
        ) : (
          <Svg width="100%" height="100%" viewBox={`0 0 ${SVG_WIDTH} ${SVG_HEIGHT}`}>
            {/* Light clean map background inspired by 183905.png */}
            <Rect x="0" y="0" width={SVG_WIDTH} height={SVG_HEIGHT} fill="#EAF1F8" />
            {/* Hooghly river subtle accent on west side */}
            <Rect x="0" y="0" width="26" height={SVG_HEIGHT} fill="#CFE6F7" />
            {/* Subtle street grid */}
            {[42, 84, 126, 168].map((y) => (
              <Line
                key={`h-${y}`}
                x1="0"
                y1={y}
                x2={SVG_WIDTH}
                y2={y}
                stroke="#DCE6F2"
                strokeWidth="1"
              />
            ))}
            {[60, 120, 180, 240, 300].map((x) => (
              <Line
                key={`v-${x}`}
                x1={x}
                y1="0"
                x2={x}
                y2={SVG_HEIGHT}
                stroke="#DCE6F2"
                strokeWidth="1"
              />
            ))}

            {/* District Label */}
            <SvgText
              x={SVG_WIDTH / 2}
              y={24}
              fill="#64748B"
              fontSize="10"
              fontWeight="700"
              textAnchor="middle"
            >
              KOLKATA CORRIDOR • ODbL OSM
            </SvgText>

            {/* Unselected route polylines */}
            {routes
              .filter((r) => r.id !== selectedRoute?.id)
              .map((r) => {
                const pts = r.geometry.coordinates
                  .map((c) => {
                    const p = projection.project(c);
                    return `${p.x},${p.y}`;
                  })
                  .join(' ');
                return (
                  <Polyline
                    key={r.id}
                    points={pts}
                    fill="none"
                    stroke="#94A3B8"
                    strokeWidth="3"
                    strokeDasharray="5,4"
                  />
                );
              })}

            {/* Selected active route polyline */}
            {selectedRoute && (
              <Polyline
                points={selectedRoute.geometry.coordinates
                  .map((c) => {
                    const p = projection.project(c);
                    return `${p.x},${p.y}`;
                  })
                  .join(' ')}
                fill="none"
                stroke={
                  selectedRoute.profile === 'safest'
                    ? colors.teal
                    : selectedRoute.profile === 'balanced'
                    ? colors.gold
                    : colors.navy
                }
                strokeWidth="5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )}

            {/* Amenity Markers */}
            {showAmenitiesLayer &&
              nearbyPlaces.slice(0, 6).map((place, i) => {
                // Keep markers within viewable Kolkata corridor frame
                const px = 65 + (i % 4) * 58;
                const py = 58 + Math.floor(i / 4) * 72;
                const fill =
                  place.category === 'police'
                    ? colors.navy
                    : place.category === 'hospital'
                    ? colors.sosEmergency
                    : colors.teal;
                return (
                  <Circle
                    key={place.id}
                    cx={px}
                    cy={py}
                    r="5.5"
                    fill={fill}
                    stroke="#FFFFFF"
                    strokeWidth="1.5"
                  />
                );
              })}

            {/* Origin Pin */}
            <Circle
              cx={origPt.x}
              cy={origPt.y}
              r="8"
              fill={colors.teal}
              stroke="#FFFFFF"
              strokeWidth="2.5"
            />
            <SvgText
              x={origPt.x}
              y={origPt.y + 3}
              fill="#FFFFFF"
              fontSize="8"
              fontWeight="800"
              textAnchor="middle"
            >
              A
            </SvgText>

            {/* Destination Pin */}
            <Circle
              cx={destPt.x}
              cy={destPt.y}
              r="8"
              fill={colors.navy}
              stroke="#FFFFFF"
              strokeWidth="2.5"
            />
            <SvgText
              x={destPt.x}
              y={destPt.y + 3}
              fill="#FFFFFF"
              fontSize="8"
              fontWeight="800"
              textAnchor="middle"
            >
              B
            </SvgText>
          </Svg>
        )}

        {/* Floating Map Action Controls (from 183905.png screen 3) */}
        <View style={styles.floatingMapControls}>
          <TouchableOpacity
            style={styles.mapIconButton}
            onPress={onRecenter}
            accessibilityLabel="Recenter map to current location"
          >
            <Text style={styles.mapIconText}>⌖</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.mapIconButton, showAmenitiesLayer && styles.mapIconButtonActive]}
            onPress={() => setShowAmenitiesLayer((v) => !v)}
            accessibilityLabel="Toggle nearby amenities layer"
          >
            <Text style={styles.mapIconText}>❖</Text>
          </TouchableOpacity>
        </View>

        {/* Bottom Endpoint Pill Legend */}
        <View style={styles.endpointOverlay}>
          <Text style={styles.endpointText} numberOfLines={1}>
            {originName} → {destinationName}
          </Text>
        </View>
      </View>

      {/* Nearby POIs quick strip */}
      {showAmenitiesLayer && nearbyPlaces.length > 0 && (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.poiRow}
        >
          {nearbyPlaces.slice(0, 5).map((p) => (
            <View key={p.id} style={styles.poiChip}>
              <Text style={styles.poiName} numberOfLines={1}>
                {p.category === 'police' ? '🛡 ' : p.category === 'hospital' ? '➕ ' : '• '}
                {p.name}
              </Text>
              <Text
                style={[
                  styles.poiStatus,
                  p.opening_status === 'reported_open'
                    ? styles.poiOpen
                    : p.opening_status === 'reported_closed'
                    ? styles.poiClosed
                    : styles.poiUnknown,
                ]}
              >
                {p.opening_status === 'reported_open'
                  ? 'Open'
                  : p.opening_status === 'reported_closed'
                  ? 'Closed'
                  : 'Unknown'}
              </Text>
            </View>
          ))}
        </ScrollView>
      )}

      {/* Route Profile Switcher */}
      {routes.length > 0 && (
        <View style={styles.routeSelectorBar}>
          {routes.map((r) => {
            const isSelected = r.id === selectedRoute?.id;
            return (
              <TouchableOpacity
                key={r.id}
                style={[styles.routeTab, isSelected && styles.routeTabSelected]}
                onPress={() => onSelectRoute?.(r.id)}
              >
                <Text
                  style={[styles.routeTabProfile, isSelected && styles.routeTabProfileSelected]}
                >
                  {r.profile === 'safest' ? 'SAFEST' : r.profile.toUpperCase()}
                </Text>
                <Text style={styles.routeTabStats}>
                  {Math.round(r.duration_seconds / 60)}m • {(r.distance_meters / 1000).toFixed(1)}km
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>
      )}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    backgroundColor: colors.surface,
    borderRadius: spacing.radiusLg,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: colors.border,
    marginVertical: spacing.xs,
    shadowColor: '#0B2545',
    shadowOpacity: 0.06,
    shadowRadius: 8,
    elevation: 3,
  },
  statusOverlay: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: spacing.md,
    paddingVertical: 6,
    backgroundColor: colors.surfaceSubtle,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  sdkBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  sdkDot: {
    width: 7,
    height: 7,
    borderRadius: 4,
    backgroundColor: colors.teal,
  },
  sdkBadgeText: {
    ...typography.caption,
    fontSize: 11,
    fontWeight: '700',
    color: colors.navy,
  },
  toggleSdkBtn: {
    backgroundColor: colors.surface,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: spacing.radiusPill,
    borderWidth: 1,
    borderColor: colors.borderStrong,
  },
  toggleSdkText: {
    ...typography.caption,
    fontSize: 10,
    fontWeight: '700',
    color: colors.navy,
  },
  canvas: {
    width: '100%',
    position: 'relative',
    backgroundColor: '#EAF1F8',
  },
  floatingMapControls: {
    position: 'absolute',
    right: 10,
    top: 10,
    gap: 8,
  },
  mapIconButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.12,
    shadowRadius: 4,
    elevation: 3,
  },
  mapIconButtonActive: {
    borderWidth: 1.5,
    borderColor: colors.teal,
  },
  mapIconText: {
    fontSize: 16,
    color: colors.navy,
    fontWeight: '700',
  },
  endpointOverlay: {
    position: 'absolute',
    left: 10,
    bottom: 10,
    right: 60,
    backgroundColor: 'rgba(255,255,255,0.92)',
    borderRadius: spacing.radiusPill,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  endpointText: {
    ...typography.caption,
    fontSize: 11,
    fontWeight: '700',
    color: colors.navy,
  },
  poiRow: {
    paddingHorizontal: spacing.sm,
    paddingVertical: 6,
    backgroundColor: colors.warmCream,
    gap: 6,
  },
  poiChip: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: spacing.radiusPill,
    paddingHorizontal: 10,
    paddingVertical: 4,
    gap: 6,
  },
  poiName: {
    ...typography.caption,
    fontSize: 11,
    fontWeight: '600',
    color: colors.textPrimary,
    maxWidth: 120,
  },
  poiStatus: {
    ...typography.caption,
    fontSize: 10,
    fontWeight: '700',
  },
  poiOpen: {
    color: colors.tealDark,
  },
  poiClosed: {
    color: colors.reportedClosed,
  },
  poiUnknown: {
    color: colors.unknownStatus,
  },
  routeSelectorBar: {
    flexDirection: 'row',
    backgroundColor: colors.surface,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  routeTab: {
    flex: 1,
    paddingVertical: 8,
    alignItems: 'center',
    borderBottomWidth: 3,
    borderBottomColor: 'transparent',
  },
  routeTabSelected: {
    backgroundColor: colors.primaryLight,
    borderBottomColor: colors.navy,
  },
  routeTabProfile: {
    ...typography.badge,
    fontSize: 10,
    color: colors.textMuted,
  },
  routeTabProfileSelected: {
    color: colors.navy,
  },
  routeTabStats: {
    ...typography.caption,
    fontSize: 10,
    color: colors.textSecondary,
    marginTop: 1,
  },
});
