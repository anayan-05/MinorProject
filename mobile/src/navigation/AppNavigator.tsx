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

const Stack = createNativeStackNavigator<RootStackParamList>();
const Tab = createBottomTabNavigator<MainTabParamList>();

/**
 * Floating dark capsule navigation bar inspired by design references (183014.png & 183905.png)
 */
const FloatingCapsuleTabBar: React.FC<BottomTabBarProps> = ({
  state,
  descriptors,
  navigation,
}) => {
  const icons: Record<string, string> = {
    HomeMap: '⌂',
    RoutesTab: '⛗',
    EmergencyTab: '✚',
    SettingsTab: '⚙',
  };

  return (
    <View style={styles.tabOuter}>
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
              accessibilityState={isFocused ? { selected: true } : {}}
              onPress={onPress}
              style={[styles.tabItem, isFocused && styles.tabItemActive]}
            >
              <Text style={[styles.tabIcon, isFocused && styles.tabIconActive]}>
                {icons[route.name] || '•'}
              </Text>
              <Text style={[styles.tabLabel, isFocused && styles.tabLabelActive]}>
                {label}
              </Text>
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
    backgroundColor: 'transparent',
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.sm,
    paddingTop: spacing.xs,
  },
  tabCapsule: {
    flexDirection: 'row',
    backgroundColor: colors.navCapsule,
    borderRadius: spacing.radiusPill,
    padding: 6,
    shadowColor: '#000',
    shadowOpacity: 0.18,
    shadowRadius: 10,
    elevation: 8,
  },
  tabItem: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 10,
    borderRadius: spacing.radiusPill,
    gap: 5,
    minHeight: 44,
  },
  tabItemActive: {
    backgroundColor: colors.goldPill,
  },
  tabIcon: {
    fontSize: 15,
    color: colors.navCapsuleInactive,
    fontWeight: '700',
  },
  tabIconActive: {
    color: colors.navy,
  },
  tabLabel: {
    ...typography.caption,
    fontSize: 11,
    fontWeight: '700',
    color: colors.navCapsuleInactive,
  },
  tabLabelActive: {
    color: colors.navy,
  },
});
