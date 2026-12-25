import type { Meeting } from '@contracts';

export function clock(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  const two = (value: number) => String(value).padStart(2, '0');
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  return hours > 0
    ? `${hours}:${two(minutes)}:${two(seconds % 60)}`
    : `${minutes}:${two(seconds % 60)}`;
}

export function dateTime(value: string, language: string): string {
  return new Date(value).toLocaleString(language, { dateStyle: 'medium', timeStyle: 'short' });
}

export function minutes({ started_at, ended_at }: Meeting): number {
  if (!ended_at) return 0;
  return Math.max(1, Math.round((Date.parse(ended_at) - Date.parse(started_at)) / 60_000));
}

export function gigabytes(bytes: number): string {
  return (bytes / 1e9).toFixed(1);
}
