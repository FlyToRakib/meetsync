/** Everything the interface may ask the main process for. */

export type ServiceState = 'starting' | 'ready' | 'restarting' | 'failed';

export interface AudioDevice {
  id: string;
  name: string;
  direction: 'input' | 'output';
  is_default: boolean;
}

export type AudioErrorCode =
  'invalid_command' | 'devices_unavailable' | 'microphone_unavailable' | 'microphone_lost';

export type AudioEvent =
  | { event: 'ready'; version: string }
  | { event: 'devices'; devices: AudioDevice[] }
  | { event: 'level'; peak: number }
  | { event: 'error'; code: AudioErrorCode; detail: string };

export interface EngineConnection {
  port: number;
  token: string;
}

export interface AppState {
  engine: ServiceState;
  audio: ServiceState;
  connection: EngineConnection | null;
}

export type MicrophoneAccess = 'granted' | 'denied';

export interface MeetSyncApi {
  getState(): Promise<AppState>;
  onState(listener: (state: AppState) => void): () => void;
  onAudio(listener: (event: AudioEvent) => void): () => void;
  listDevices(): Promise<void>;
  startMeter(device: string | null): Promise<MicrophoneAccess>;
  stopMeter(): Promise<void>;
  retry(): Promise<void>;
}

export const channels = {
  getState: 'state:get',
  state: 'state:changed',
  audio: 'audio:event',
  listDevices: 'audio:list-devices',
  startMeter: 'audio:start-meter',
  stopMeter: 'audio:stop-meter',
  retry: 'services:retry',
} as const;
