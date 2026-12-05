/**
 * Every text the consent dialog shows exists in Swedish.
 *
 * Was: the dialog never opened, so nobody saw that consent.termsOfService,
 * consent.privacyPolicy and their descriptions were missing from every
 * locale; the first two boxes would have read as raw keys.
 * Now: each consent.* key ConsentModal uses has a Swedish text.
 */
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import sv from '../locales/sv.json';

const source = readFileSync('src/components/Auth/ConsentModal.tsx', 'utf8');
const keys = [...new Set([...source.matchAll(/'(consent\.[A-Za-z]+)'/g)].map((m) => m[1] ?? ''))];

const lookup = (key: string): unknown =>
  key.split('.').reduce<unknown>(
    (node, part) => (node && typeof node === 'object' ? (node as Record<string, unknown>)[part] : undefined),
    sv,
  );

describe('consent dialog texts', () => {
  it('finds the keys the dialog uses', () => {
    expect(keys).toEqual(expect.arrayContaining(['consent.termsOfService', 'consent.voiceProcessing']));
  });

  it.each(keys)('%s has a Swedish text', (key) => {
    expect(typeof lookup(key)).toBe('string');
  });
});
