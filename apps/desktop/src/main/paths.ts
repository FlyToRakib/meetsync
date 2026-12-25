import { join } from 'node:path';
import { app } from 'electron';

const windows = process.platform === 'win32';

/** Programs built from this repository. Packaged paths arrive with the installer work. */
export function servicePaths(): { python: string; audio: string } {
  const root = join(app.getAppPath(), '..', '..');
  return {
    python: windows
      ? join(root, 'engine', '.venv', 'Scripts', 'python.exe')
      : join(root, 'engine', '.venv', 'bin', 'python'),
    audio: join(root, 'audio-helper', 'target', 'debug', `meetsync-audio${windows ? '.exe' : ''}`),
  };
}
