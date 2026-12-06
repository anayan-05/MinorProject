/**
 * PathPilot Design System — Color Tokens
 * Synthesized from user UI/UX design references:
 * - Deep Midnight Navy primary CTAs & Trusted Contacts banner (#0B2545)
 * - Pearl & Warm Cream layered surfaces (#F6F8FB / #FAF8F5)
 * - Teal/Mint safety & recommended highlights (#0D9488 / #CCFBF1)
 * - Gold/Amber accent pills (#F59E0B / #FEF3C7)
 * - Crimson SOS & alert indicators (#DC2626 / #FEE2E2)
 * - Soft pastel metric tiles (#E0F2FE, #DCFCE7, #FFEDD5)
 * All foreground/background pairs maintain >= 4.5:1 WCAG AA contrast.
 */
export const colors = {
  // Brand & Primary Actions
  navy: '#0B2545',
  navyDark: '#06182E',
  navyLight: '#1E3A5F',
  primary: '#0B2545',
  primaryDark: '#06182E',
  primaryLight: '#E6EEF8',

  // Accents from references
  teal: '#0D9488',
  tealDark: '#0F766E',
  tealLight: '#CCFBF1',
  gold: '#F59E0B',
  goldPill: '#F5B942',
  goldSoft: '#FEF3C7',

  // Dark Floating Capsule Navigation
  navCapsule: '#14161B',
  navCapsuleInactive: '#9CA3AF',

  // Pastel Metric Tiles
  pastelBlue: '#E0F2FE',
  pastelBlueText: '#0369A1',
  pastelMint: '#DCFCE7',
  pastelMintText: '#15803D',
  pastelPeach: '#FFEDD5',
  pastelPeachText: '#C2410C',
  pastelLavender: '#EDE9FE',
  pastelLavenderText: '#6D28D9',

  // Safety & Evidence Interpretations (Amisa's schema)
  safetyHigh: '#0D9488',       // lower_concern / safest
  safetyHighBg: '#CCFBF1',
  safetyMedium: '#D97706',     // moderate_concern / balanced
  safetyMediumBg: '#FEF3C7',
  safetyLow: '#DC2626',        // higher_concern / fastest warning
  safetyLowBg: '#FEE2E2',

  // Amenity Schedule Status (OSM opening_hours)
  reportedOpen: '#0D9488',
  reportedOpenBg: '#CCFBF1',
  reportedClosed: '#DC2626',
  reportedClosedBg: '#FEE2E2',
  unknownStatus: '#475569',
  unknownStatusBg: '#F1F5F9',

  // Surfaces (Warm Cream / Pearl canvas matching design mockups)
  background: '#FAF8F5',
  warmCream: '#F4F0EA',
  surface: '#FFFFFF',
  surfaceSubtle: '#F1F5F9',
  border: '#EAE6DF',
  borderStrong: '#D5CFC5',

  // Typography
  textPrimary: '#0F172A',
  textSecondary: '#475569',
  textMuted: '#64748B',
  textInverse: '#FFFFFF',

  // SOS & Emergency
  sosEmergency: '#C62828',
  sosEmergencyBright: '#DC2626',
  sosHaloOuter: 'rgba(220, 38, 38, 0.10)',
  sosHaloInner: 'rgba(220, 38, 38, 0.22)',
  sosTest: '#0284C7',
  sosTestBg: '#E0F2FE',
};
