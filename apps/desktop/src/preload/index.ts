import { contextBridge, ipcRenderer, type IpcRendererEvent } from 'electron';
import { channels, type MeetSyncApi } from '@shared/ipc';

function listen(channel: string, listener: (value: never) => void): () => void {
  const handler = (_: IpcRendererEvent, value: unknown): void => {
    listener(value as never);
  };
  ipcRenderer.on(channel, handler);
  return () => {
    ipcRenderer.off(channel, handler);
  };
}

const ask =
  <Value>(channel: string) =>
  (...values: unknown[]) =>
    ipcRenderer.invoke(channel, ...values) as Promise<Value>;

const api: MeetSyncApi = {
  platform: process.platform === 'darwin' ? 'mac' : 'windows',
  getState: ask(channels.getState),
  onState: (listener) => listen(channels.state, listener),
  onAudio: (listener) => listen(channels.audio, listener),
  listDevices: ask(channels.listDevices),
  startTest: ask(channels.startTest),
  stopTest: ask(channels.stopTest),
  startSession: ask(channels.startSession),
  stopSession: ask(channels.stopSession),
  pauseSession: ask(channels.pauseSession),
  setMode: ask(channels.setMode),
  toggleMini: ask(channels.toggleMini),
  openPrivacySettings: ask(channels.openPrivacySettings),
  save: ask(channels.save),
  retry: ask(channels.retry),
};

contextBridge.exposeInMainWorld('meetsync', api);
