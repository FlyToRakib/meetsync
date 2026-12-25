import { join } from 'node:path';
import { app } from 'electron';

const windows = process.platform === 'win32';
const exe = windows ? '.exe' : '';

export interface EngineFiles {
  python: string;
  /** The folder with the engine's code and uv.lock. */
  source: string;
  /** Only in the installed app, which sets up its own Python. */
  install: { uv: string; folder: string } | null;
}

function pythonIn(environment: string): string {
  return windows ? join(environment, 'Scripts', 'python.exe') : join(environment, 'bin', 'python');
}

export function engineFiles(): EngineFiles {
  if (app.isPackaged) {
    const folder = join(app.getPath('userData'), 'engine');
    return {
      python: pythonIn(join(folder, 'env')),
      source: join(process.resourcesPath, 'engine'),
      install: { uv: join(process.resourcesPath, 'bin', `uv${exe}`), folder },
    };
  }
  const source = join(app.getAppPath(), '..', '..', 'engine');
  return { python: pythonIn(join(source, '.venv')), source, install: null };
}

export function audioHelper(): string {
  return app.isPackaged
    ? join(process.resourcesPath, 'bin', `meetsync-audio${exe}`)
    : join(app.getAppPath(), '..', '..', 'audio-helper', 'target', 'debug', `meetsync-audio${exe}`);
}
