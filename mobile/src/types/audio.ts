import { AudioAnalysisResponse } from './api';

export type AudioRecordingStatus = 'idle' | 'recording' | 'analysing' | 'completed' | 'error';

export interface AudioState {
  status: AudioRecordingStatus;
  durationSeconds: number;
  userConsentGranted: boolean;
  latestAnalysis: AudioAnalysisResponse | null;
  error: string | null;
}
