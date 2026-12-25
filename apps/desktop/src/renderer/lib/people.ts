import type { Segment, Person } from '@contracts';
import type { TFunction } from 'i18next';

/** The given name, or "Client 2" when several people spoke. */
export function clientName(
  number: number | null | undefined,
  speakers: Person[],
  t: TFunction,
): string {
  const given = speakers.find((speaker) => speaker.number === number)?.name;
  if (given) return given;
  return number != null && speakers.length > 1
    ? t('live.clientNumber', { number })
    : t('live.client');
}

/** Everyone heard so far in a running meeting, before they have names. */
export function heardSpeakers(segments: Segment[]): Person[] {
  const numbers = new Set(segments.flatMap(({ speaker }) => speaker ?? []));
  return [...numbers].map((number) => ({ number, name: '' }));
}

/** Notes call people "You", "Client" or "Client 2". */
export function ownerName(owner: string, speakers: Person[], t: TFunction): string {
  const number = /^client (\d+)$/i.exec(owner)?.[1];
  if (number) return clientName(Number(number), speakers, t);
  return t(`owner.${owner}`, { defaultValue: owner });
}
