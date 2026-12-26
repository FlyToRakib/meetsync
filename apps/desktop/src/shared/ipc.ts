/** Everything the interface may ask the main process for. */

import type { StartSession } from '@contracts';

export type ServiceState = 'starting' | 'installing' | 'ready' | 'restarting' | 'failed';

export interface AudioDevice {
  id: string;
  name: string;
  direction: 'input' | 'output';
  is_default: boolean;
}

export type AudioErrorCode =
  | 'invalid_command'
  | 'devices_unavailable'
  | 'microphone_unavailable'
  | 'microphone_lost'
  | 'meeting_audio_unavailable'
  | 'engine_unavailable'
  | 'client_output_unavailable'
  | 'user_output_unavailable';

export type AudioEvent =
  | { event: 'ready'; version: string }
  | { event: 'devices'; devices: AudioDevice[] }
  | { event: 'levels'; microphone: number; meeting: number }
  | { event: 'speaking'; client: boolean; user: boolean }
  | { event: 'wrong_microphone'; app: string | null; microphone: string | null }
  | { event: 'started' }
  | { event: 'stopped' }
  | { event: 'error'; code: AudioErrorCode; detail: string };

export interface EngineConnection {
  port: number;
  token: string;
}

/** What the client hears. */
export type VoiceMode = 'real' | 'ai' | 'muted';

export interface SessionOptions extends Required<Omit<StartSession, 'resume'>> {
  microphone: string | null;
  /** The virtual microphone that the meeting app listens to. */
  clientOutput: string | null;
  /** Headphones for translated voice. */
  userOutput: string | null;
  /** Loudness of the client's own voice during the Bangla voice, from 0 to 1. */
  original: number;
}

export interface LiveSession {
  meetingId: number;
  startedAt: string;
  speak: boolean;
  listen: SessionOptions['listen'];
  mode: VoiceMode;
  paused: boolean;
}

export interface AppState {
  engine: ServiceState;
  audio: ServiceState;
  connection: EngineConnection | null;
  live: LiveSession | null;
  /** A newer version that can be downloaded. */
  update: string | null;
}

export type MicrophoneAccess = 'granted' | 'denied';

/** `null` when it worked, otherwise the reason. */
export type Result = string | null;

export interface MeetSyncApi {
  platform: 'mac' | 'windows';
  getState(): Promise<AppState>;
  onState(listener: (state: AppState) => void): () => void;
  onAudio(listener: (event: AudioEvent) => void): () => void;
  listDevices(): Promise<void>;
  startTest(device: string | null): Promise<MicrophoneAccess>;
  stopTest(): Promise<void>;
  startSession(options: SessionOptions): Promise<Result>;
  stopSession(): Promise<Result>;
  pauseSession(paused: boolean): Promise<Result>;
  setMode(mode: VoiceMode): Promise<void>;
  toggleMini(): Promise<void>;
  openPrivacySettings(): Promise<void>;
  save(name: string, text: string): Promise<boolean>;
  retry(): Promise<void>;
}

export const channels = {
  getState: 'state:get',
  state: 'state:changed',
  audio: 'audio:event',
  listDevices: 'audio:list-devices',
  startTest: 'audio:start-test',
  stopTest: 'audio:stop-test',
  startSession: 'session:start',
  stopSession: 'session:stop',
  pauseSession: 'session:pause',
  setMode: 'session:mode',
  toggleMini: 'window:mini',
  openPrivacySettings: 'system:privacy',
  save: 'file:save',
  retry: 'services:retry',
} as const;
