/** The found version without its "v" if it is newer, otherwise null. */
export function newerVersion(current: string, found: string): string | null {
  const parse = (version: string) => /^v?(\d+)\.(\d+)\.(\d+)$/.exec(version)?.slice(1).map(Number);
  const [now, next] = [parse(current), parse(found)];
  if (!now || !next) return null;
  const changed = next.findIndex((part, index) => part !== now[index]);
  return changed >= 0 && (next[changed] ?? 0) > (now[changed] ?? 0) ? next.join('.') : null;
}
