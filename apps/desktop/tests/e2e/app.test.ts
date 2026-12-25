import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import { _electron as electron, expect, test, type ElectronApplication } from '@playwright/test';

let app: ElectronApplication;
let data: string;

test.beforeEach(async () => {
  data = mkdtempSync(join(tmpdir(), 'meetsync-'));
  app = await electron.launch({ args: ['.', `--user-data-dir=${data}`, '--lang=en-US'] });
});

test.afterEach(async () => {
  await app.close();
  rmSync(data, { recursive: true, force: true, maxRetries: 5 });
});

test('starts, shows this computer and changes language', async () => {
  const page = await app.firstWindow();
  await expect(page.getByRole('status')).toHaveText('Ready', { timeout: 30_000 });
  await expect(page.getByText('Processor')).toBeVisible();

  await page.getByRole('button', { name: 'Settings' }).click();
  await page.getByLabel('App language').selectOption('bn');
  await expect(page.getByRole('heading', { name: 'সেটিংস' })).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', 'bn');
});

test('recovers when the engine stops', async () => {
  const page = await app.firstWindow();
  const status = page.getByRole('status');
  await expect(status).toHaveText('Ready', { timeout: 30_000 });

  const port = await page.evaluate(async () => (await window.meetsync.getState()).connection?.port);
  killListener(Number(port));
  await expect(status).toHaveText('Reconnecting');
  await expect(status).toHaveText('Ready', { timeout: 30_000 });
  await expect(page.getByText('Processor')).toBeVisible();
});

test('has no accessibility problems in either theme', async () => {
  const page = await app.firstWindow();
  await expect(page.getByText('Processor')).toBeVisible({ timeout: 30_000 });
  for (const theme of ['light', 'dark']) {
    await page.getByRole('button', { name: 'Settings' }).click();
    await page.getByLabel('Theme').selectOption(theme);
    for (const name of ['Settings', 'Meetings', 'Home']) {
      await page.getByRole('button', { name }).click();
      // Electron cannot open the extra page that axe uses by default.
      const { violations } = await new AxeBuilder({ page }).setLegacyMode().analyze();
      expect(violations, `${theme} ${name}`).toEqual([]);
    }
  }
});

/** End the engine the way a crash would, using only the port it listens on. */
function killListener(port: number): void {
  if (process.platform === 'win32') {
    const script = `Stop-Process -Force -Id (Get-NetTCPConnection -State Listen -LocalPort ${port}).OwningProcess`;
    execFileSync('powershell', ['-NoProfile', '-Command', script]);
  } else {
    const pid = execFileSync('lsof', ['-t', `-iTCP:${port}`, '-sTCP:LISTEN'])
      .toString()
      .trim();
    process.kill(Number(pid), 'SIGKILL');
  }
}
