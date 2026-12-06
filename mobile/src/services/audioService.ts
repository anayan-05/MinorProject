import { NativeModules, PermissionsAndroid, Platform } from 'react-native';
import { AudioAnalysisResponse } from '../types/api';
import { apiClient } from './apiClient';

export interface AudioRecordingCallbacks {
  onTick?: (seconds: number) => void;
  onAnalysisComplete?: (result: AudioAnalysisResponse) => void;
  onError?: (error: string) => void;
}

class AudioService {
  private isRecording: boolean = false;
  private durationSeconds: number = 0;
  private timerId: any = null;
  private userConsentGranted: boolean = false;
  private simulateMicDenied: boolean = false;

  public setSimulateMicDenied(denied: boolean) {
    this.simulateMicDenied = denied;
  }

  public setConsent(granted: boolean) {
    this.userConsentGranted = granted;
  }

  public hasConsent(): boolean {
    return this.userConsentGranted;
  }

  public isCurrentlyRecording(): boolean {
    return this.isRecording;
  }

  public async requestMicPermission(): Promise<boolean> {
    if (this.simulateMicDenied) return false;

    if (Platform.OS === 'android' && PermissionsAndroid?.request) {
      try {
        const res = await PermissionsAndroid.request(
          PermissionsAndroid.PERMISSIONS.RECORD_AUDIO,
          {
            title: 'PathPilot Audio Guardian',
            message:
              'Audio is processed ephemerally in RAM only when you tap Start. Nothing is saved or recorded covertly.',
            buttonPositive: 'Allow',
            buttonNegative: 'Deny',
          }
        );
        return res === PermissionsAndroid.RESULTS.GRANTED;
      } catch {
        // Test fallback
      }
    }
    return true;
  }

  public async startRecording(callbacks?: AudioRecordingCallbacks): Promise<void> {
    if (!this.userConsentGranted) {
      throw new Error('User consent must be explicitly granted before starting audio capture.');
    }

    const permitted = await this.requestMicPermission();
    if (!permitted) {
      throw new Error('Microphone permission denied. Audio monitoring remains disabled.');
    }

    const nativeAudio = NativeModules?.PathPilotAudio;
    if (Platform.OS === 'android' && nativeAudio?.startCapture) {
      await nativeAudio.startCapture();
    }

    this.isRecording = true;
    this.durationSeconds = 0;

    this.timerId = setInterval(() => {
      this.durationSeconds += 1;
      callbacks?.onTick?.(this.durationSeconds);

      // Ephemeral 5-second window aligned with Debajyoti's audio contract
      if (this.durationSeconds >= 5) {
        this.stopRecording(callbacks);
      }
    }, 1000);
  }

  public async stopRecording(
    callbacks?: AudioRecordingCallbacks
  ): Promise<AudioAnalysisResponse | null> {
    if (!this.isRecording) return null;

    if (this.timerId) {
      clearInterval(this.timerId);
      this.timerId = null;
    }

    this.isRecording = false;
    let wavBase64: string | undefined;

    const nativeAudio = NativeModules?.PathPilotAudio;
    if (Platform.OS === 'android' && nativeAudio?.stopAndGetWavBase64) {
      try {
        const nativeRes = await nativeAudio.stopAndGetWavBase64();
        wavBase64 = nativeRes?.wavBase64;
      } catch {
        // Continue to API / mock analysis
      }
    }

    try {
      const result = await apiClient.analyseAudio({
        duration_seconds: Math.max(1, this.durationSeconds),
        sample_rate: 16000,
        wavBase64,
      });

      callbacks?.onAnalysisComplete?.(result);
      return result;
    } catch (err) {
      const msg = (err as Error).message;
      callbacks?.onError?.(msg);
      throw err;
    }
  }

  public reset() {
    if (this.timerId) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
    this.isRecording = false;
    this.durationSeconds = 0;
  }
}

export const audioService = new AudioService();
