import { join } from 'node:path';
import { BrowserWindow, shell, type BrowserWindowConstructorOptions } from 'electron';

export const APP_ORIGIN = 'app://meetsync';

let mainWindow: BrowserWindow | null = null;
let miniWindow: BrowserWindow | null = null;

function open(options: BrowserWindowConstructorOptions, hash = ''): BrowserWindow {
  const window = new BrowserWindow({
    show: false,
    title: 'MeetSync',
    ...options,
    webPreferences: {
      preload: join(import.meta.dirname, '../preload/index.cjs'),
      contextIsolation: true,
      sandbox: true,
      nodeIntegration: false,
      // Captions must keep moving while the meeting app is in front.
      backgroundThrottling: false,
    },
  });
  window.once('ready-to-show', () => {
    window.show();
  });
  // The app never shows other sites inside its own window.
  window.webContents.on('will-navigate', (event) => {
    event.preventDefault();
  });
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('https://')) void shell.openExternal(url);
    return { action: 'deny' };
  });
  void window.loadURL(`${process.env.ELECTRON_RENDERER_URL ?? `${APP_ORIGIN}/index.html`}${hash}`);
  return window;
}

/** Closing the window during a meeting only puts it away. */
export function showMainWindow(isLive: () => boolean): void {
  if (mainWindow) {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
    mainWindow.focus();
    return;
  }
  const window = open({
    width: 1180,
    height: 760,
    minWidth: 960,
    minHeight: 640,
    backgroundColor: '#ffffff',
  });
  mainWindow = window;
  window.on('close', (event) => {
    if (!isLive()) return;
    event.preventDefault();
    if (process.platform === 'darwin') window.hide();
    else window.minimize();
  });
  window.on('closed', () => {
    mainWindow = null;
    closeMiniWindow();
  });
}

export function toggleMiniWindow(): void {
  if (miniWindow) {
    closeMiniWindow();
    return;
  }
  const window = open(
    {
      width: 420,
      height: 230,
      minWidth: 320,
      minHeight: 180,
      alwaysOnTop: true,
      fullscreenable: false,
      maximizable: false,
      minimizable: false,
    },
    '#mini',
  );
  miniWindow = window;
  window.setAlwaysOnTop(true, 'floating');
  window.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  window.on('closed', () => {
    miniWindow = null;
  });
}

export function closeMiniWindow(): void {
  miniWindow?.close();
}

/** Quitting must not be stopped by a running meeting. */
export function releaseWindows(): void {
  mainWindow?.removeAllListeners('close');
}
