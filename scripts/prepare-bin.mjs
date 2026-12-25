/** Collect the programs that are shipped inside the installer. */
import { execFileSync } from 'node:child_process';
import { chmodSync, copyFileSync, mkdirSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import process from 'node:process';

const root = join(import.meta.dirname, '..');
const windows = process.platform === 'win32';
const exe = windows ? '.exe' : '';
const target = join(root, 'apps', 'desktop', 'build', 'bin');

execFileSync('cargo', ['build', '--release', '--locked'], {
  cwd: join(root, 'audio-helper'),
  stdio: 'inherit',
});
const uv = execFileSync(windows ? 'where' : 'which', ['uv'])
  .toString()
  .split(/\r?\n/)[0];

rmSync(target, { recursive: true, force: true });
mkdirSync(target, { recursive: true });
const programs = {
  uv,
  'meetsync-audio': join(root, 'audio-helper', 'target', 'release', `meetsync-audio${exe}`),
};
for (const [name, source] of Object.entries(programs)) {
  const file = join(target, `${name}${exe}`);
  copyFileSync(source, file);
  chmodSync(file, 0o755);
}
