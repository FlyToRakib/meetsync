import { expect, test } from 'vitest';
import bn from '@/locales/bn.json';
import en from '@/locales/en.json';

function texts(value: object, path = ''): [string, string][] {
  return Object.entries(value).flatMap(([key, child]: [string, unknown]) =>
    typeof child === 'object' && child !== null
      ? texts(child, `${path}${key}.`)
      : [[`${path}${key}`, String(child)] as [string, string]],
  );
}

const placeholders = (text: string) => (text.match(/{{\w+}}/g) ?? []).sort();

test('English and Bangla have the same texts and placeholders', () => {
  const english = texts(en);
  const bangla = new Map(texts(bn));
  expect([...bangla.keys()].sort()).toEqual(english.map(([key]) => key).sort());
  for (const [key, text] of english) {
    expect(placeholders(bangla.get(key) ?? ''), key).toEqual(placeholders(text));
  }
});
