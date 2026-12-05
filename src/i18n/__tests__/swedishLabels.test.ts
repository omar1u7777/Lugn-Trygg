/**
 * The labels a tester still found in English are Swedish.
 *
 * Was: RelaxingSounds and AIMusicGenerator compared i18n.language with 'sv',
 * so a browser set to "sv-SE" got the English track names. The journal said
 * "Skriv i Zen Mode" and "Digital Journaling", the goals card "Wellness-Mål",
 * the rewards card "milestone", and the dashboard offered 4-7-8 breathing as
 * a 1-minute exercise while the recommendation called it 4 minutes.
 * Now: the language is matched by prefix, the texts are Swedish and every
 * view takes the 4-7-8 length from one constant.
 */
import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import sv from '../locales/sv.json';
import { isSwedishLanguage } from '../language';
import { BREATHING_478_MINUTES } from '../../constants/recommendations';

const sourceFiles = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === '__tests__' ? [] : sourceFiles(path);
    return /\.(ts|tsx)$/.test(name) && !/\.test\./.test(name) ? [path] : [];
  });

describe('Swedish labels', () => {
  it('treats every Swedish locale code as Swedish', () => {
    expect(isSwedishLanguage('sv')).toBe(true);
    expect(isSwedishLanguage('sv-SE')).toBe(true);
    expect(isSwedishLanguage('en')).toBe(false);
    expect(isSwedishLanguage(undefined)).toBe(false);
  });

  it('no component compares the language with the bare code', () => {
    const offenders = sourceFiles('src').filter((f) =>
      /language\s*===\s*['"]sv['"]/.test(readFileSync(f, 'utf8')),
    );
    expect(offenders).toEqual([]);
  });

  it('says Hälsomål and milstolpe', () => {
    const texts = (node: unknown): string[] =>
      typeof node === 'string' ? [node]
        : node && typeof node === 'object' ? Object.values(node).flatMap(texts) : [];
    expect(texts(sv).filter((t) => /wellness-?mål|milestone/i.test(t))).toEqual([]);
  });

  it('the journal speaks Swedish', () => {
    const src = readFileSync('src/components/JournalHub.tsx', 'utf8');
    expect(src).not.toMatch(/Skriv i Zen Mode|>\s*Zen Mode\s*</);
    expect(src).not.toMatch(/Digital Journaling/);
    expect(src).toMatch(/Skriv i zenläge/);
    expect(src).toMatch(/Digital dagbok/);
  });

  it('4-7-8 breathing is the same length everywhere', () => {
    expect(BREATHING_478_MINUTES).toBe(4);
    const hub = readFileSync('src/components/WellnessHub.tsx', 'utf8');
    const line = hub.split('\n').find((l) => l.includes("technique: '4-7-8'")) ?? '';
    expect(line).toMatch(/duration:\s*BREATHING_478_MINUTES/);
  });
});
