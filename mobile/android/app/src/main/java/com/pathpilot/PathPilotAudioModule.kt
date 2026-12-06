package com.pathpilot

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.util.Base64
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import com.facebook.react.modules.core.DeviceEventManagerModule
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Arrays
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Ephemeral, user-started Audio Guardian native module.
 * Enforces Debajyoti's privacy_and_android_constraints.md:
 * - 16,000 Hz, 16-bit Mono PCM captured strictly in volatile RAM (0 bytes written to flash/disk).
 * - Persistent visible Android notification ("PathPilot Audio Guardian Active") with [Stop Monitoring].
 * - Zeroes RAM buffer immediately after Base64 handoff.
 */
class PathPilotAudioModule(private val reactContext: ReactApplicationContext) :
    ReactContextBaseJavaModule(reactContext) {

  companion object {
    const val CHANNEL_ID = "pathpilot_audio_guardian"
    const val NOTIFICATION_ID = 4102
    const val ACTION_STOP_MONITORING = "com.pathpilot.ACTION_STOP_AUDIO_GUARDIAN"
    const val SAMPLE_RATE = 16000
    const val MAX_DURATION_SEC = 5
  }

  private val isRecording = AtomicBoolean(false)
  private var audioRecord: AudioRecord? = null
  private var recordingThread: Thread? = null
  private var pcmBuffer = ByteArrayOutputStream()
  private var stopReceiverRegistered = false

  private val stopReceiver = object : BroadcastReceiver() {
    override fun onReceive(context: Context?, intent: Intent?) {
      if (intent?.action == ACTION_STOP_MONITORING) {
        stopInternal()
        emitEvent("PathPilotAudioStoppedByNotification")
      }
    }
  }

  override fun getName(): String = "PathPilotAudio"

  private fun emitEvent(eventName: String) {
    if (reactContext.hasActiveReactInstance()) {
      reactContext
          .getJSModule(DeviceEventManagerModule.RCTDeviceEventEmitter::class.java)
          .emit(eventName, null)
    }
  }

  private fun showPersistentNotification() {
    val nm = reactContext.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      val channel = NotificationChannel(
          CHANNEL_ID,
          "PathPilot Audio Guardian",
          NotificationManager.IMPORTANCE_LOW
      ).apply {
        description = "Visible indicator when user-started acoustic cue monitoring is active"
      }
      nm.createNotificationChannel(channel)
    }

    if (!stopReceiverRegistered) {
      val filter = IntentFilter(ACTION_STOP_MONITORING)
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        reactContext.registerReceiver(stopReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
      } else {
        reactContext.registerReceiver(stopReceiver, filter)
      }
      stopReceiverRegistered = true
    }

    val stopIntent = Intent(ACTION_STOP_MONITORING).apply {
      setPackage(reactContext.packageName)
    }
    val stopPendingIntent = PendingIntent.getBroadcast(
        reactContext,
        0,
        stopIntent,
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    val notification = NotificationCompat.Builder(reactContext, CHANNEL_ID)
        .setContentTitle("PathPilot Audio Guardian Active")
        .setContentText("Listening for acoustic safety cues (Advisory only)")
        .setSmallIcon(android.R.drawable.ic_btn_speak_now)
        .setPriority(NotificationCompat.PRIORITY_LOW)
        .setOngoing(true)
        .addAction(android.R.drawable.ic_media_pause, "Stop Monitoring", stopPendingIntent)
        .build()

    nm.notify(NOTIFICATION_ID, notification)
  }

  private fun cancelNotification() {
    val nm = reactContext.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    nm.cancel(NOTIFICATION_ID)
  }

  @ReactMethod
  fun startCapture(promise: Promise) {
    val micGranted = ContextCompat.checkSelfPermission(
        reactContext, Manifest.permission.RECORD_AUDIO
    ) == PackageManager.PERMISSION_GRANTED

    if (!micGranted) {
      promise.reject("MIC_PERMISSION_DENIED", "RECORD_AUDIO permission is required")
      return
    }
    if (isRecording.get()) {
      promise.resolve(true)
      return
    }

    val minBuf = AudioRecord.getMinBufferSize(
        SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
    )
    if (minBuf <= 0) {
      promise.reject("AUDIO_INIT_ERROR", "Unable to allocate audio buffer")
      return
    }

    try {
      val recorder = AudioRecord(
          MediaRecorder.AudioSource.MIC,
          SAMPLE_RATE,
          AudioFormat.CHANNEL_IN_MONO,
          AudioFormat.ENCODING_PCM_16BIT,
          minBuf * 2
      )
      if (recorder.state != AudioRecord.STATE_INITIALIZED) {
        recorder.release()
        promise.reject("AUDIO_INIT_ERROR", "AudioRecord failed to initialize")
        return
      }

      pcmBuffer = ByteArrayOutputStream()
      audioRecord = recorder
      isRecording.set(true)
      showPersistentNotification()
      recorder.startRecording()

      recordingThread = Thread {
        val chunk = ByteArray(minBuf)
        val maxBytes = SAMPLE_RATE * 2 * MAX_DURATION_SEC
        while (isRecording.get()) {
          val read = recorder.read(chunk, 0, chunk.size)
          if (read > 0) {
            synchronized(pcmBuffer) {
              if (pcmBuffer.size() < maxBytes) {
                pcmBuffer.write(chunk, 0, read)
              }
            }
          }
        }
      }.apply { start() }

      promise.resolve(true)
    } catch (e: SecurityException) {
      promise.reject("MIC_PERMISSION_DENIED", e.message, e)
    } catch (e: Exception) {
      promise.reject("AUDIO_START_ERROR", e.message, e)
    }
  }

  private fun stopInternal(): ByteArray {
    isRecording.set(false)
    try {
      audioRecord?.stop()
    } catch (_: Exception) {}
    try {
      audioRecord?.release()
    } catch (_: Exception) {}
    audioRecord = null
    try {
      recordingThread?.join(500)
    } catch (_: Exception) {}
    recordingThread = null
    cancelNotification()

    val rawPcm: ByteArray
    synchronized(pcmBuffer) {
      rawPcm = pcmBuffer.toByteArray()
      pcmBuffer.reset()
    }
    return rawPcm
  }

  @ReactMethod
  fun stopAndGetWavBase64(promise: Promise) {
    try {
      val rawPcm = stopInternal()
      val wavBytes = encodePcmToWav(rawPcm, SAMPLE_RATE, 1, 16)
      val base64 = Base64.encodeToString(wavBytes, Base64.NO_WRAP)

      // Zero sensitive RAM arrays immediately after encoding
      Arrays.fill(rawPcm, 0.toByte())
      Arrays.fill(wavBytes, 0.toByte())

      val result = Arguments.createMap().apply {
        putString("wavBase64", base64)
        putInt("sampleRate", SAMPLE_RATE)
        putDouble("durationSeconds", rawPcm.size.toDouble() / (SAMPLE_RATE * 2))
      }
      promise.resolve(result)
    } catch (e: Exception) {
      promise.reject("AUDIO_STOP_ERROR", e.message, e)
    }
  }

  private fun encodePcmToWav(pcm: ByteArray, sampleRate: Int, channels: Int, bitsPerSample: Int): ByteArray {
    val byteRate = sampleRate * channels * bitsPerSample / 8
    val blockAlign = (channels * bitsPerSample / 8).toShort()
    val header = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN).apply {
      put("RIFF".toByteArray())
      putInt(36 + pcm.size)
      put("WAVE".toByteArray())
      put("fmt ".toByteArray())
      putInt(16)
      putShort(1) // PCM
      putShort(channels.toShort())
      putInt(sampleRate)
      putInt(byteRate)
      putShort(blockAlign)
      putShort(bitsPerSample.toShort())
      put("data".toByteArray())
      putInt(pcm.size)
    }.array()
    return header + pcm
  }
}
