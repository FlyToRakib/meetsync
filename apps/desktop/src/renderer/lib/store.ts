import type { Hardware } from '@contracts';
import { create } from 'zustand';
import type { AppState, AudioDevice, AudioErrorCode } from '@shared/ipc';
import { followEngine } from './engine-client';

interface Store {
  services: AppState;
  hardware: Hardware | null;
  devices: AudioDevice[];
  level: number;
  audioError: AudioErrorCode | null;
}

export const useStore = create<Store>(() => ({
  services: { engine: 'starting', audio: 'starting', connection: null },
  hardware: null,
  devices: [],
  level: 0,
  audioError: null,
}));

/** Connect the store to the main process and the engine. Call once. */
export function connectStore(): void {
  let port: number | undefined;
  let stopFollowing: (() => void) | undefined;

  const applyState = (services: AppState): void => {
    const audioStarted =
      services.audio === 'ready' && useStore.getState().services.audio !== 'ready';
    useStore.setState({ services });
    if (audioStarted) void window.meetsync.listDevices();

    const { connection } = services;
    if (connection?.port === port) return;
    port = connection?.port;
    stopFollowing?.();
    stopFollowing = connection
      ? followEngine(connection, ({ body }) => {
          if (body.type === 'engine_ready') useStore.setState({ hardware: body.status.hardware });
        })
      : undefined;
  };

  window.meetsync.onAudio((event) => {
    if (event.event === 'devices') useStore.setState({ devices: event.devices });
    if (event.event === 'level') useStore.setState({ level: event.peak });
    if (event.event === 'error') useStore.setState({ audioError: event.code, level: 0 });
  });
  window.meetsync.onState(applyState);
  void window.meetsync.getState().then(applyState);
}
