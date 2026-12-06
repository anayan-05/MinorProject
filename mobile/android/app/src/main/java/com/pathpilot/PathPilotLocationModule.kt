package com.pathpilot

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import androidx.core.content.ContextCompat
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod

/**
 * Native Android GPS / Location module for PathPilot.
 * Uses Android LocationManager to detect GPS provider status and fetch last-known position.
 */
class PathPilotLocationModule(private val reactContext: ReactApplicationContext) :
    ReactContextBaseJavaModule(reactContext) {

  override fun getName(): String = "PathPilotLocation"

  @ReactMethod
  fun isGpsEnabled(promise: Promise) {
    try {
      val lm = reactContext.getSystemService(Context.LOCATION_SERVICE) as LocationManager
      val gps = lm.isProviderEnabled(LocationManager.GPS_PROVIDER)
      val net = lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)
      promise.resolve(gps || net)
    } catch (e: Exception) {
      promise.reject("GPS_CHECK_FAILED", e.message, e)
    }
  }

  @ReactMethod
  fun getCurrentPosition(promise: Promise) {
    try {
      val fineGranted = ContextCompat.checkSelfPermission(
          reactContext, Manifest.permission.ACCESS_FINE_LOCATION
      ) == PackageManager.PERMISSION_GRANTED
      val coarseGranted = ContextCompat.checkSelfPermission(
          reactContext, Manifest.permission.ACCESS_COARSE_LOCATION
      ) == PackageManager.PERMISSION_GRANTED

      if (!fineGranted && !coarseGranted) {
        promise.reject("PERMISSION_DENIED", "Location permission not granted")
        return
      }

      val lm = reactContext.getSystemService(Context.LOCATION_SERVICE) as LocationManager
      val gpsEnabled = lm.isProviderEnabled(LocationManager.GPS_PROVIDER)
      val netEnabled = lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)
      if (!gpsEnabled && !netEnabled) {
        promise.reject("GPS_DISABLED", "Location providers are turned off")
        return
      }

      val providers = lm.getProviders(true)
      var bestLocation: Location? = null
      for (provider in providers) {
        val loc = lm.getLastKnownLocation(provider) ?: continue
        if (bestLocation == null || loc.accuracy < bestLocation.accuracy) {
          bestLocation = loc
        }
      }

      if (bestLocation == null) {
        promise.reject("LOCATION_UNAVAILABLE", "No cached or active GPS fix available yet")
        return
      }

      val result = Arguments.createMap().apply {
        putDouble("longitude", bestLocation.longitude)
        putDouble("latitude", bestLocation.latitude)
        putDouble("accuracy", bestLocation.accuracy.toDouble())
        putDouble("timestamp", bestLocation.time.toDouble())
      }
      promise.resolve(result)
    } catch (e: SecurityException) {
      promise.reject("PERMISSION_DENIED", e.message, e)
    } catch (e: Exception) {
      promise.reject("LOCATION_ERROR", e.message, e)
    }
  }
}
