import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { _electron as electron, expect, test } from '@playwright/test';

const executablePath =
  process.platform === 'win32'
    ? 'dist/win-unpacked/MeetSync.exe'
    : 'dist/mac-arm64/MeetSync.app/Contents/MacOS/MeetSync';

test('the installed app sets up its engine on first launch', async () => {
  test.setTimeout(15 * 60_000);
  const data = mkdtempSync(join(tmpdir(), 'meetsync-'));
  const app = await electron.launch({
    executablePath,
    args: [`--user-data-dir=${data}`, '--lang=en-US'],
  });
  try {
    const page = await app.firstWindow();
    await page.getByRole('button', { name: 'Skip' }).click();
    const status = page.getByRole('complementary').getByRole('status');
    await expect(status).toHaveText('Ready', { timeout: 14 * 60_000 });
    await expect(page.getByText(/one-time download/)).toBeVisible();
  } finally {
    await app.close();
    rmSync(data, { recursive: true, force: true, maxRetries: 5 });
  }
});
