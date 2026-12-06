import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { createBottomTabNavigator, BottomTabBarProps } from '@react-navigation/bottom-tabs';

import { RootStackParamList, MainTabParamList } from './types';
import { HomeScreen } from '../screens/HomeScreen';
import { OnboardingPermissionsScreen } from '../screens/OnboardingPermissionsScreen';
import { DestinationSearchScreen } from '../screens/DestinationSearchScreen';
import { RouteAlternativesScreen } from '../screens/RouteAlternativesScreen';
import { RouteDetailEvidenceScreen } from '../screens/RouteDetailEvidenceScreen';
import { ReviewInsightsScreen } from '../screens/ReviewInsightsScreen';
import { EmergencyResourcesScreen } from '../screens/EmergencyResourcesScreen';
import { AudioConsentCaptureScreen } from '../screens/AudioConsentCaptureScreen';
import { SosPreviewConfirmScreen } from '../screens/SosPreviewConfirmScreen';
import { PrivacySettingsScreen } from '../screens/PrivacySettingsScreen';

import { colors } from '../theme/colors';
import { typography } from '../theme/typography';
import { spacing } from '../theme/spacing';
import { HomeIcon, RouteIcon, ShieldIcon, SettingsIcon } from '../components/AppIcons';

const Stack = createNativeStackNavigator<RootStackParamList>();
const Tab = createBottomTabNavigator<MainTabParamList>();

/**
 * Floating obsidian capsule navigation bar with warm gold active pill
 * matching the reference UI/UX mockups.
 */
const FloatingCapsuleTabBar: React.FC<BottomTabBarProps> = ({
  state,
  descriptors,
  navigation,
}) => {
  const renderIcon = (routeName: string, iconColor: string) => {
    switch (routeName) {
      case 'HomeMap':
        return <HomeIcon size={18} color={iconColor} />;
      case 'RoutesTab':
        return <RouteIcon size={18} color={iconColor} />;
      case 'EmergencyTab':
        return <ShieldIcon size={18} color={iconColor} />;
      default:
        return <SettingsIcon size={18} color={iconColor} />;
    }
  };

  return (
    <View style={styles.tabOuter} pointerEvents="box-none">
      <View style={styles.tabCapsule}>
        {state.routes.map((route, index) => {
          const { options } = descriptors[route.key];
          const label =
            typeof options.tabBarLabel === 'string' ? options.tabBarLabel : route.name;
          const isFocused = state.index === index;

          const onPress = () => {
            const event = navigation.emit({
              type: 'tabPress',
              target: route.key,
              canPreventDefault: true,
            });
            if (!isFocused && !event.defaultPrevented) {
              navigation.navigate(route.name);
            }
          };

          return (
            <TouchableOpacity
              key={route.key}
              accessibilityRole="button"
              accessibilityLabel={label}
              accessibilityState={isFocused ? { selected: true } : {}}
              onPress={onPress}
              activeOpacity={0.85}
              style={[styles.tabItem, isFocused ? styles.tabItemActive : styles.tabItemIdle]}
            >
              {renderIcon(route.name, isFocused ? colors.navy : '#E5E7EB')}
              {isFocused && (
                <Text style={styles.tabLabelActive} numberOfLines={1}>
                  {label}
                </Text>
              )}
            </TouchableOpacity>
          );
        })}
      </View>
    </View>
  );
};

const MainTabsNavigator = () => {
  return (
    <Tab.Navigator
      tabBar={(props) => <FloatingCapsuleTabBar {...props} />}
      screenOptions={{ headerShown: false }}
    >
      <Tab.Screen name="HomeMap" component={HomeScreen} options={{ tabBarLabel: 'Home' }} />
      <Tab.Screen
        name="RoutesTab"
        component={RouteAlternativesScreen}
        options={{ tabBarLabel: 'Routes' }}
      />
      <Tab.Screen
        name="EmergencyTab"
        component={EmergencyResourcesScreen}
        options={{ tabBarLabel: 'Safety' }}
      />
      <Tab.Screen
        name="SettingsTab"
        component={PrivacySettingsScreen}
        options={{ tabBarLabel: 'Settings' }}
      />
    </Tab.Navigator>
  );
};

export const AppNavigator = () => {
  return (
    <NavigationContainer>
      <Stack.Navigator
        initialRouteName="OnboardingPermissions"
        screenOptions={{
          headerStyle: {
            backgroundColor: colors.surface,
          },
          headerTintColor: colors.navy,
          headerTitleStyle: {
            fontWeight: '700',
          },
          headerShadowVisible: false,
        }}
      >
        <Stack.Screen
          name="OnboardingPermissions"
          component={OnboardingPermissionsScreen}
          options={{ headerShown: false }}
        />
        <Stack.Screen
          name="MainTabs"
          component={MainTabsNavigator}
          options={{ headerShown: false }}
        />
        <Stack.Screen
          name="DestinationSearch"
          component={DestinationSearchScreen}
          options={{ title: 'Where are you heading?' }}
        />
        <Stack.Screen
          name="RouteAlternatives"
          component={RouteAlternativesScreen}
          options={{ title: 'Routes for You' }}
        />
        <Stack.Screen
          name="RouteDetailEvidence"
          component={RouteDetailEvidenceScreen}
          options={{ title: 'Explainable Evidence' }}
        />
        <Stack.Screen
          name="ReviewInsights"
          component={ReviewInsightsScreen}
          options={{ title: 'Corridor Perceptions (NLP)' }}
        />
        <Stack.Screen
          name="EmergencyResources"
          component={EmergencyResourcesScreen}
          options={{ title: 'Emergency & Helplines' }}
        />
        <Stack.Screen
          name="AudioConsentCapture"
          component={AudioConsentCaptureScreen}
          options={{ title: 'Audio Guardian' }}
        />
        <Stack.Screen
          name="SosPreviewConfirm"
          component={SosPreviewConfirmScreen}
          options={{ title: 'SOS & Location Share' }}
        />
        <Stack.Screen
          name="PrivacySettings"
          component={PrivacySettingsScreen}
          options={{ title: 'Privacy & Debug Settings' }}
        />
      </Stack.Navigator>
    </NavigationContainer>
  );
};

const styles = StyleSheet.create({
  tabOuter: {
    position: 'absolute',
    left: 16,
    right: 16,
    bottom: 14,
    backgroundColor: 'transparent',
  },
  tabCapsule: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: colors.navCapsule,
    borderRadius: spacing.radiusPill,
    padding: 6,
    gap: 6,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.24,
    shadowRadius: 16,
    elevation: 12,
  },
  tabItem: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: spacing.radiusPill,
    minHeight: 46,
  },
  tabItemIdle: {
    flex: 1,
    backgroundColor: '#22262F',
    paddingHorizontal: 10,
  },
  tabItemActive: {
    flex: 1.85,
    backgroundColor: colors.goldPill,
    paddingHorizontal: 14,
    gap: 6,
  },
  tabLabelActive: {
    ...typography.caption,
    fontSize: 12,
    fontWeight: '800',
    color: colors.navy,
  },
});
