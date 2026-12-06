export interface EmergencyContact {
  id: string;
  name: string;
  relation: string;
  phone: string;
  isPrimary: boolean;
}

export interface VerifiedHelpline {
  id: string;
  title: string;
  phone: string;
  organization: string;
  availableHours: string;
  verificationSource: string;
  isVerified: boolean;
}

export interface SosState {
  isCountdownActive: boolean;
  countdownSeconds: number;
  isSending: boolean;
  confirmedStatus: 'idle' | 'test_confirmed' | 'sent' | 'cancelled' | 'failed';
  lastResponseTimestamp: string | null;
  testMode: boolean;
  error: string | null;
}
