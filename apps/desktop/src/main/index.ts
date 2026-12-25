import { randomBytes } from 'node:crypto';
import { join, normalize, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import { writeFile } from 'node:fs/promises';
import {
  app,
  BrowserWindow,
  dialog,
  globalShortcut,
  ipcMain,
  net,
  protocol,
  session,
  shell,
  systemPreferences,
  type IpcMainInvokeEvent,
} from 'electron';
import {
  channels,
  type AppState,
  type MicrophoneAccess,
  type SessionOptions,
  type VoiceMode,
} from '@shared/ipc';
import { installEngine } from './install';
import { audioHelper, engineFiles } from './paths';
import { SessionController } from './session';
import { findUpdate } from './updates';
import { Service } from './supervisor';
import {
  APP_ORIGIN,
  closeMiniWindow,
  releaseWindows,
  showMainWindow,
  toggleMiniWindow,
} from './window';

const devUrl = process.env.ELECTRON_RENDERER_URL;
const origin = devUrl ? new URL(devUrl).origin : APP_ORIGIN;

protocol.registerSchemesAsPrivileged([
  { scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true } },
]);

const state: AppState = {
  engine: 'starting',
  audio: 'starting',
  connection: null,
  live: null,
  update: null,
};
let engine: Service;
let audio: Service;

function broadcast(channel: string, value: unknown): void {
  for (const window of BrowserWindow.getAllWindows()) window.webContents.send(channel, value);
}

function update(change: Partial<AppState>): void {
  Object.assign(state, change);
  broadcast(channels.state, state);
}

const meeting = new SessionController({
  state: () => state,
  update: (live) => {
    const ended = state.live !== null && live === null;
    const began = state.live === null && live !== null;
    update({ live });
    if (began) registerShortcuts();
    if (ended) {
      globalShortcut.unregisterAll();
      closeMiniWindow();
    }
  },
  audio: (command) => {
    audio.send(command);
  },
});

/** Only during a meeting, so that other apps keep their shortcuts the rest of the time. */
function registerShortcuts(): void {
  const toggle = (mode: VoiceMode) => () => {
    void meeting.setMode(state.live?.mode === mode ? 'ai' : mode);
  };
  globalShortcut.register('Control+Alt+V', toggle('real'));
  globalShortcut.register('Control+Alt+M', toggle('muted'));
  globalShortcut.register('Control+Alt+O', toggleMiniWindow);
}

function createServices(): void {
  const token = randomBytes(32).toString('hex');
  const { python, source } = engineFiles();
  engine = new Service({
    name: 'engine',
    command: python,
    args: ['-m', 'meetsync', '--data-dir', app.getPath('userData'), '--origin', origin],
    env: { ...process.env, MEETSYNC_TOKEN: token, PYTHONUTF8: '1', PYTHONPATH: source },
    onState: (engineState) => {
      update(
        engineState === 'ready'
          ? { engine: engineState }
          : { engine: engineState, connection: null },
      );
      if (engineState === 'ready') void meeting.recover();
    },
    onMessage: ({ event, port }) => {
      if (event === 'ready' && typeof port === 'number') update({ connection: { port, token } });
    },
  });
  audio = new Service({
    name: 'audio',
    command: audioHelper(),
    onState: (audioState) => {
      update({ audio: audioState });
      if (audioState === 'ready') void meeting.recover();
    },
    onMessage: (message) => {
      if (message.event === 'stopped') meeting.helperStopped();
      broadcast(channels.audio, message);
    },
  });
}

async function startEngine(): Promise<void> {
  const files = engineFiles();
  if (files.install) update({ engine: 'installing' });
  try {
    await installEngine(files);
  } catch (error) {
    console.error(error);
    update({ engine: 'failed' });
    return;
  }
  engine.start();
}

async function requestMicrophone(): Promise<MicrophoneAccess> {
  if (process.platform !== 'darwin') return 'granted';
  return (await systemPreferences.askForMediaAccess('microphone')) ? 'granted' : 'denied';
}

function handle(channel: string, action: (...values: never[]) => unknown): void {
  ipcMain.handle(channel, (event: IpcMainInvokeEvent, ...values: unknown[]) => {
    if (!event.senderFrame?.url.startsWith(`${origin}/`)) throw new Error('Unknown sender');
    return action(...(values as never[]));
  });
}

function registerHandlers(): void {
  handle(channels.getState, () => state);
  handle(channels.listDevices, () => {
    audio.send({ cmd: 'list_devices' });
  });
  handle(channels.startTest, async (device: string | null) => {
    const access = await requestMicrophone();
    if (access === 'granted' && !state.live) {
      audio.send({ cmd: 'start', microphone: device, meeting: false, engine: null });
    }
    return access;
  });
  handle(channels.stopTest, () => {
    if (!state.live) audio.send({ cmd: 'stop' });
  });
  handle(channels.startSession, async (options: SessionOptions) => {
    if ((await requestMicrophone()) === 'denied') return 'microphone_denied';
    return meeting.start(options);
  });
  handle(channels.stopSession, () => meeting.stop());
  handle(channels.pauseSession, (paused: boolean) => meeting.pause(paused));
  handle(channels.setMode, (mode: VoiceMode) => meeting.setMode(mode));
  handle(channels.toggleMini, toggleMiniWindow);
  handle(channels.openPrivacySettings, () =>
    shell.openExternal(
      process.platform === 'darwin'
        ? 'x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone'
        : 'ms-settings:privacy-microphone',
    ),
  );
  handle(channels.save, async (name: string, text: string) => {
    const { filePath } = await dialog.showSaveDialog({
      defaultPath: name.replace(/[\\/:*?"<>|]/g, ' ').trim(),
      filters: [{ name: 'Markdown', extensions: ['md'] }],
    });
    if (!filePath) return false;
    await writeFile(filePath, text, 'utf8');
    return true;
  });
  handle(channels.retry, async () => {
    if (state.audio === 'failed') audio.start();
    if (state.engine === 'failed') await startEngine();
  });
}

function serveInterface(): void {
  const root = join(import.meta.dirname, '../renderer');
  protocol.handle('app', (request) => {
    const file = normalize(join(root, decodeURIComponent(new URL(request.url).pathname)));
    if (!file.startsWith(root + sep)) return new Response(null, { status: 404 });
    return net.fetch(pathToFileURL(file).toString());
  });
}

if (app.requestSingleInstanceLock()) {
  const show = (): void => {
    showMainWindow(() => state.live !== null);
  };
  app.on('second-instance', show);

  void app.whenReady().then(() => {
    // The interface itself needs no browser permissions; the audio helper owns the microphone.
    session.defaultSession.setPermissionRequestHandler((_contents, _permission, decide) => {
      decide(false);
    });
    serveInterface();
    createServices();
    registerHandlers();
    show();
    void startEngine();
    audio.start();
    void findUpdate().then((version) => {
      if (version) update({ update: version });
    });
    app.on('activate', show);
  });

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
  });

  app.on('before-quit', releaseWindows);

  let stopped = false;
  app.on('will-quit', (event) => {
    if (stopped) return;
    event.preventDefault();
    void Promise.all([engine.stop(), audio.stop()]).finally(() => {
      stopped = true;
      app.quit();
    });
  });
} else {
  app.quit();
}
