import { contextBridge, ipcRenderer, type IpcRendererEvent } from 'electron';
import { channels, type AppState, type MeetSyncApi } from '@shared/ipc';

function listen(channel: string, listener: (value: never) => void): () => void {
  const handler = (_: IpcRendererEvent, value: unknown): void => {
    listener(value as never);
  };
  ipcRenderer.on(channel, handler);
  return () => {
    ipcRenderer.off(channel, handler);
  };
}

const api: MeetSyncApi = {
  getState: () => ipcRenderer.invoke(channels.getState) as Promise<AppState>,
  onState: (listener) => listen(channels.state, listener),
  onAudio: (listener) => listen(channels.audio, listener),
  listDevices: () => ipcRenderer.invoke(channels.listDevices) as Promise<void>,
  startMeter: (device) =>
    ipcRenderer.invoke(channels.startMeter, device) as ReturnType<MeetSyncApi['startMeter']>,
  stopMeter: () => ipcRenderer.invoke(channels.stopMeter) as Promise<void>,
  retry: () => ipcRenderer.invoke(channels.retry) as Promise<void>,
};

contextBridge.exposeInMainWorld('meetsync', api);
