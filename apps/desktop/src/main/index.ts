import { randomBytes } from 'node:crypto';
import { join, normalize, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  app,
  BrowserWindow,
  ipcMain,
  net,
  protocol,
  session,
  systemPreferences,
  type IpcMainInvokeEvent,
} from 'electron';
import { channels, type AppState, type MicrophoneAccess } from '@shared/ipc';
import { servicePaths } from './paths';
import { Service } from './supervisor';
import { APP_ORIGIN, createWindow } from './window';

const devUrl = process.env.ELECTRON_RENDERER_URL;
const origin = devUrl ? new URL(devUrl).origin : APP_ORIGIN;

protocol.registerSchemesAsPrivileged([
  { scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true } },
]);

const state: AppState = { engine: 'starting', audio: 'starting', connection: null };
let engine: Service;
let audio: Service;

function broadcast(channel: string, value: unknown): void {
  for (const window of BrowserWindow.getAllWindows()) window.webContents.send(channel, value);
}

function update(change: Partial<AppState>): void {
  Object.assign(state, change);
  broadcast(channels.state, state);
}

function createServices(): void {
  const paths = servicePaths();
  const token = randomBytes(32).toString('hex');
  engine = new Service({
    name: 'engine',
    command: paths.python,
    args: ['-m', 'meetsync', '--data-dir', app.getPath('userData'), '--origin', origin],
    env: { ...process.env, MEETSYNC_TOKEN: token, PYTHONUTF8: '1' },
    onState: (engineState) => {
      update(
        engineState === 'ready'
          ? { engine: engineState }
          : { engine: engineState, connection: null },
      );
    },
    onMessage: ({ event, port }) => {
      if (event === 'ready' && typeof port === 'number') update({ connection: { port, token } });
    },
  });
  audio = new Service({
    name: 'audio',
    command: paths.audio,
    onState: (audioState) => {
      update({ audio: audioState });
    },
    onMessage: (message) => {
      broadcast(channels.audio, message);
    },
  });
}

async function requestMicrophone(): Promise<MicrophoneAccess> {
  if (process.platform !== 'darwin') return 'granted';
  return (await systemPreferences.askForMediaAccess('microphone')) ? 'granted' : 'denied';
}

function handle(channel: string, action: (argument: unknown) => unknown): void {
  ipcMain.handle(channel, (event: IpcMainInvokeEvent, argument: unknown) => {
    if (!event.senderFrame?.url.startsWith(`${origin}/`)) throw new Error('Unknown sender');
    return action(argument);
  });
}

function registerHandlers(): void {
  handle(channels.getState, () => state);
  handle(channels.listDevices, () => {
    audio.send({ cmd: 'list_devices' });
  });
  handle(channels.startMeter, async (device) => {
    const access = await requestMicrophone();
    if (access === 'granted') {
      audio.send({ cmd: 'start_meter', device: typeof device === 'string' ? device : null });
    }
    return access;
  });
  handle(channels.stopMeter, () => {
    audio.send({ cmd: 'stop_meter' });
  });
  handle(channels.retry, () => {
    if (state.engine === 'failed') engine.start();
    if (state.audio === 'failed') audio.start();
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
  app.on('second-instance', () => {
    const window = BrowserWindow.getAllWindows()[0];
    if (window?.isMinimized()) window.restore();
    window?.focus();
  });

  void app.whenReady().then(() => {
    // The interface itself needs no browser permissions; the audio helper owns the microphone.
    session.defaultSession.setPermissionRequestHandler((_contents, _permission, decide) => {
      decide(false);
    });
    serveInterface();
    createServices();
    registerHandlers();
    createWindow();
    engine.start();
    audio.start();
    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
  });

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
  });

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
