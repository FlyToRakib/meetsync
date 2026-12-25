import { app, net } from 'electron';
import { newerVersion } from './version';

const RELEASES = 'https://api.github.com/repos/FlyToRakib/meetsync/releases?per_page=1';

/** The newest published version, if it is newer than this one. Being offline is not a problem. */
export async function findUpdate(): Promise<string | null> {
  if (!app.isPackaged) return null;
  try {
    const response = await net.fetch(RELEASES, { signal: AbortSignal.timeout(10_000) });
    if (!response.ok) return null;
    const [release] = (await response.json()) as { tag_name: string }[];
    return release ? newerVersion(app.getVersion(), release.tag_name) : null;
  } catch {
    return null;
  }
}
