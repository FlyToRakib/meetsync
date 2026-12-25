import { expect, test } from 'vitest';
import { newerVersion } from '../../src/main/version';

test.each([
  ['0.1.0', 'v0.2.0', '0.2.0'],
  ['0.9.0', 'v0.10.0', '0.10.0'],
  ['0.2.0', 'v0.2.0', null],
  ['0.2.0', 'v0.1.9', null],
  ['1.0.0', 'v0.9.9', null],
  ['0.2.0', 'nightly', null],
])('%s and %s', (current, found, expected) => {
  expect(newerVersion(current, found)).toBe(expected);
});
