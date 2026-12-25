import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { EngineFiles } from './paths';

/**
 * Installs the engine's libraries with uv, exactly as listed in uv.lock.
 * Nothing happens when this version is already installed.
 */
export async function installEngine(files: EngineFiles): Promise<void> {
  if (!files.install) return;
  const { uv, folder } = files.install;
  // NVIDIA's driver installs this program.
  const cuda =
    process.platform === 'win32' &&
    existsSync(join(process.env.SystemRoot ?? 'C:\\Windows', 'System32', 'nvidia-smi.exe'));
  const version = createHash('sha256')
    .update(readFileSync(join(files.source, 'uv.lock')))
    .update(String(cuda))
    .digest('hex');
  const marker = join(folder, 'installed');
  if (existsSync(marker) && readFileSync(marker, 'utf8') === version) return;

  rmSync(marker, { force: true });
  const args = ['sync', '--frozen', '--no-dev', '--no-install-project', '--managed-python'];
  if (cuda) args.push('--extra', 'cuda');
  await run(uv, [...args, '--project', files.source], {
    ...process.env,
    UV_PROJECT_ENVIRONMENT: join(folder, 'env'),
    UV_PYTHON_INSTALL_DIR: join(folder, 'python'),
    UV_CACHE_DIR: join(folder, 'cache'),
    UV_NO_CONFIG: '1',
  });
  rmSync(join(folder, 'cache'), { recursive: true, force: true });
  writeFileSync(marker, version);
}

function run(command: string, args: string[], env: NodeJS.ProcessEnv): Promise<void> {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      env,
      stdio: ['ignore', 'ignore', 'pipe'],
      windowsHide: true,
    });
    child.stderr.on('data', (data: Buffer) => {
      console.error(`[install] ${data.toString().trimEnd()}`);
    });
    child.once('error', reject);
    child.once('close', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`Installation stopped with code ${code ?? 'unknown'}`));
    });
  });
}
