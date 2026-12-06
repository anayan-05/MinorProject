import React from 'react';
import Svg, { Path, Circle, Rect } from 'react-native-svg';

interface IconProps {
  size?: number;
  color?: string;
}

export const HomeIcon: React.FC<IconProps> = ({ size = 18, color = '#0F172A' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Path
      d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5.5v-6h-5v6H4a1 1 0 0 1-1-1v-9.5Z"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </Svg>
);

export const RouteIcon: React.FC<IconProps> = ({ size = 18, color = '#0F172A' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Circle cx="6" cy="18" r="2.5" stroke={color} strokeWidth={2} />
    <Circle cx="18" cy="6" r="2.5" stroke={color} strokeWidth={2} />
    <Path
      d="M8.5 18H13a3 3 0 0 0 3-3V9.5A2.5 2.5 0 0 0 13.5 7H10a2 2 0 0 1-2-2"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </Svg>
);

export const ShieldIcon: React.FC<IconProps> = ({ size = 18, color = '#0F172A' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Path
      d="M12 3L4 6.5V12c0 4.8 3.4 8.2 8 9.5 4.6-1.3 8-4.7 8-9.5V6.5L12 3Z"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </Svg>
);

export const ShieldAlertIcon: React.FC<IconProps> = ({ size = 22, color = '#FFFFFF' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Path
      d="M12 2.5L4 6v5.8c0 5 3.4 8.6 8 10 4.6-1.4 8-5 8-10V6l-8-3.5Z"
      fill={color}
      fillOpacity={0.22}
      stroke={color}
      strokeWidth={2}
      strokeLinejoin="round"
    />
    <Path d="M12 8.2v4.3" stroke={color} strokeWidth={2.2} strokeLinecap="round" />
    <Circle cx="12" cy="15.8" r="1.2" fill={color} />
  </Svg>
);

export const SettingsIcon: React.FC<IconProps> = ({ size = 18, color = '#0F172A' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Circle cx="12" cy="12" r="3" stroke={color} strokeWidth={2} />
    <Path
      d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"
      stroke={color}
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </Svg>
);

export const SearchIcon: React.FC<IconProps> = ({ size = 18, color = '#475569' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Circle cx="11" cy="11" r="7" stroke={color} strokeWidth={2} />
    <Path d="M20 20l-3.5-3.5" stroke={color} strokeWidth={2} strokeLinecap="round" />
  </Svg>
);

export const MicIcon: React.FC<IconProps> = ({ size = 19, color = '#0B2545' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Rect x="9" y="3" width="6" height="11" rx="3" stroke={color} strokeWidth={2} />
    <Path
      d="M5 11a7 7 0 0 0 14 0M12 18v3M9 21h6"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </Svg>
);

export const BellIcon: React.FC<IconProps> = ({ size = 18, color = '#0B2545' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Path
      d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9ZM13.73 21a2 2 0 0 1-3.46 0"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </Svg>
);

export const LocationPinIcon: React.FC<IconProps> = ({ size = 14, color = '#0D9488' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Path
      d="M12 21s-6.5-5.7-6.5-11a6.5 6.5 0 1 1 13 0c0 5.3-6.5 11-6.5 11Z"
      stroke={color}
      strokeWidth={2.2}
      strokeLinejoin="round"
    />
    <Circle cx="12" cy="10" r="2.2" fill={color} />
  </Svg>
);

export const PhoneIcon: React.FC<IconProps> = ({ size = 17, color = '#0D9488' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Path
      d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.79 19.79 0 0 1 2.12 4.18 2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.12.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.58 2.81.7A2 2 0 0 1 22 16.92Z"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </Svg>
);

export const UsersIcon: React.FC<IconProps> = ({ size = 19, color = '#FFFFFF' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Circle cx="9" cy="8" r="3.5" stroke={color} strokeWidth={2} />
    <Path
      d="M3 19c0-3 2.7-5 6-5s6 2 6 5"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
    />
    <Path
      d="M16 5.5a3 3 0 0 1 0 5.5M21 19c0-2.3-1.6-4-3.8-4.6"
      stroke={color}
      strokeWidth={2}
      strokeLinecap="round"
    />
  </Svg>
);

export const MedicalIcon: React.FC<IconProps> = ({ size = 18, color = '#DC2626' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Rect x="3" y="3" width="18" height="18" rx="5" stroke={color} strokeWidth={2} />
    <Path d="M12 8v8M8 12h8" stroke={color} strokeWidth={2.2} strokeLinecap="round" />
  </Svg>
);

export const LockIcon: React.FC<IconProps> = ({ size = 17, color = '#0D9488' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Rect x="5" y="11" width="14" height="10" rx="3" stroke={color} strokeWidth={2} />
    <Path d="M8 11V7a4 4 0 0 1 8 0v4" stroke={color} strokeWidth={2} strokeLinecap="round" />
  </Svg>
);

export const ServerIcon: React.FC<IconProps> = ({ size = 17, color = '#0369A1' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Rect x="3" y="4" width="18" height="7" rx="2" stroke={color} strokeWidth={2} />
    <Rect x="3" y="13" width="18" height="7" rx="2" stroke={color} strokeWidth={2} />
    <Circle cx="7" cy="7.5" r="1" fill={color} />
    <Circle cx="7" cy="16.5" r="1" fill={color} />
  </Svg>
);

export const SlidersIcon: React.FC<IconProps> = ({ size = 17, color = '#D97706' }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <Path d="M4 7h16M4 17h16" stroke={color} strokeWidth={2} strokeLinecap="round" />
    <Circle cx="9" cy="7" r="2.5" fill="#FFFFFF" stroke={color} strokeWidth={2} />
    <Circle cx="15" cy="17" r="2.5" fill="#FFFFFF" stroke={color} strokeWidth={2} />
  </Svg>
);
