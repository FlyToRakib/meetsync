import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import {
  _electron as electron,
  expect,
  test,
  type ElectronApplication,
  type Page,
} from '@playwright/test';
import { channels } from '../../src/shared/ipc';

let app: ElectronApplication;
let page: Page;
let data: string;
const python = join(
  '../../engine/.venv',
  ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']),
);

const go = (name: string) =>
  page.getByRole('navigation').getByRole('button', { name, exact: true }).click();

test.beforeEach(async () => {
  data = mkdtempSync(join(tmpdir(), 'meetsync-'));
  execFileSync(python, ['tests/e2e/seed.py', data]);
  app = await electron.launch({ args: ['.', `--user-data-dir=${data}`, '--lang=en-US'] });
  page = await app.firstWindow();
  await page.getByRole('button', { name: 'Skip' }).click();
  await expect(page.getByRole('complementary').getByRole('status')).toHaveText('Ready', {
    timeout: 30_000,
  });
});

test.afterEach(async () => {
  await app.close();
  rmSync(data, { recursive: true, force: true, maxRetries: 5 });
});

test('starts and changes language', async () => {
  await go('Settings');
  await expect(page.getByText('Processor')).toBeVisible();
  await page.getByLabel('App language').selectOption('bn');
  await expect(page.getByRole('heading', { name: 'সেটিংস', exact: true })).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', 'bn');
});

test('guides a new user to the first meeting', async () => {
  for (const theme of ['light', 'dark']) {
    await go('Settings');
    await page.getByLabel('Theme').selectOption(theme);
    await page.getByRole('button', { name: 'Show the first-time guide' }).click();
    for (const title of [
      'Welcome to MeetSync',
      'Download the MeetSync AI',
      'Check your microphone',
      'Your first meeting',
    ]) {
      await expect(page.getByRole('heading', { name: title })).toBeFocused();
      if (title.startsWith('Download')) {
        await expect(page.getByText(/one-time download/)).toBeVisible();
      }
      await page.screenshot({ path: `test-results/guide-${theme}-${title}.png` });
      const { violations } = await new AxeBuilder({ page }).setLegacyMode().analyze();
      expect(violations, `${theme} ${title}`).toEqual([]);
      await page.getByRole('button', { name: /Continue|Set up my first meeting/ }).click();
    }
    await expect(page.getByRole('heading', { name: 'Start a meeting' })).toBeVisible();
  }
  // It is shown only once.
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Start a meeting' })).toBeVisible();
});

test('offers what is missing before a meeting can start', async () => {
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeDisabled();
  await expect(page.getByText(/one-time download/)).toBeVisible();
  await expect(page.getByText('Download Meeting notes first.')).toBeVisible();
  await page.getByLabel('When I speak, my client hears').selectOption('english');
  await expect(page.getByLabel('Let me check each sentence first')).toBeVisible();
});

test('shows notes with their proof and finds words', async () => {
  await go('Meetings');
  await page.getByLabel('Search everything that was said').fill('ডলার');
  await page.getByText('এক হাজার ডলার লাগবে।').click();
  await expect(page.getByRole('heading', { name: 'Decisions' })).toBeVisible();
  await page.getByRole('button', { name: 'Show in transcript' }).click();
  await expect(page.locator('li:focus')).toContainText('এক হাজার ডলার');

  await page.getByLabel('Client 2').fill('Sara');
  await page.getByLabel('Client 2').blur();
  await expect(
    page.getByRole('listitem').filter({ hasText: 'Please send the offer.' }),
  ).toContainText('Sara');

  await page.getByRole('button', { name: 'Edit' }).click();
  await page.getByLabel('Summary').fill('We agreed on the price.');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('We agreed on the price.')).toBeVisible();

  await page.getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByText('Your meeting notes will appear here.')).toBeVisible();
});

test('shows a running meeting', async () => {
  const state = await page.evaluate(() => window.meetsync.getState());
  const live = {
    meetingId: 1,
    startedAt: new Date().toISOString(),
    speak: true,
    listen: 'captions',
    mode: 'ai',
    paused: false,
  };
  await app.evaluate(
    ({ BrowserWindow }, { channel, next }) => {
      BrowserWindow.getAllWindows()[0]?.webContents.send(channel, next);
    },
    { channel: channels.state, next: { ...state, live } },
  );
  await expect(page.getByText('Corrected English')).toBeVisible();
  await expect(page.getByRole('log')).toContainText('It will cost $1,000.');
  await expect(page.getByRole('button', { name: 'Use my real voice' })).toBeVisible();
  await app.evaluate(({ BrowserWindow }, channel) => {
    BrowserWindow.getAllWindows()[0]?.webContents.send(channel, {
      event: 'wrong_microphone',
      app: 'Google Chrome',
      microphone: 'MacBook Air Microphone',
    });
  }, channels.audio);
  await expect(page.getByRole('alert')).toContainText('your client hears your real voice');
  await page.screenshot({ path: 'test-results/live.png', animations: 'disabled' });
  const { violations } = await new AxeBuilder({ page }).setLegacyMode().analyze();
  expect(violations).toEqual([]);
  await page.getByRole('button', { name: 'End meeting' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
});

test('keeps tasks and terms', async () => {
  await go('Action items');
  // The change is saved first and then shown.
  await page.getByLabel(/Send the offer/).click();
  await expect(page.getByLabel(/Send the offer/)).toBeChecked();
  await go('Dictionary');
  await page.getByLabel('New name or term').fill('WooCommerce');
  await page.getByRole('button', { name: 'Add' }).click();
  await page.getByRole('button', { name: 'Remove WooCommerce' }).click();
  await expect(page.getByText('WooCommerce', { exact: true })).toBeHidden();
});

test('recovers when the engine stops', async () => {
  const status = page.getByRole('complementary').getByRole('status');
  const port = await page.evaluate(async () => (await window.meetsync.getState()).connection?.port);
  killListener(Number(port));
  await expect(status).toHaveText('Reconnecting');
  await expect(status).toHaveText('Ready', { timeout: 30_000 });
  await expect(page.getByText('Website project')).toBeVisible();
});

test('has no accessibility problems in either theme', async () => {
  for (const theme of ['light', 'dark']) {
    await go('Settings');
    await page.getByLabel('Theme').selectOption(theme);
    for (const name of ['Home', 'Meetings', 'Action items', 'Dictionary', 'Settings']) {
      await go(name);
      if (name === 'Meetings') {
        await page.getByRole('button', { name: /Website project/ }).click();
        await expect(page.getByRole('heading', { name: 'Decisions' })).toBeVisible();
      }
      await page.screenshot({
        path: `test-results/${theme}-${name}.png`,
        animations: 'disabled',
      });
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
