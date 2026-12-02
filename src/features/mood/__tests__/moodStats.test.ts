/**
 * One rule for mood statistics, the same in every view.
 *
 * The same 129 logs gave an average of 5.0 on one page and 3.2 on another:
 * the dashboard converted older entries stored on the sentiment scale (-1..1)
 * or with 0, and Data Storytelling read them as 0. The cases are shared with
 * the backend's tests (shared/mood_stats_cases.json), so the two cannot drift.
 */
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { calculateMoodStats, formatMoodTimestamp } from '../moodStats';

interface Case {
  name: string;
  today: string;
  logs: Array<Record<string, unknown>>;
  expected: { total: number; scored: number; average: number | null; positivePercentage: number | null; streak: number };
}

const { cases } = JSON.parse(readFileSync(join(process.cwd(), 'shared', 'mood_stats_cases.json'), 'utf8')) as { cases: Case[] };

describe('calculateMoodStats', () => {
  it.each(cases.map((c) => [c.name, c] as const))('%s', (_name, c) => {
    // Noon in Stockholm on the case's day.
    const now = new Date(`${c.today}T11:00:00Z`);

    expect(calculateMoodStats(c.logs, now)).toEqual(c.expected);
  });
});

describe('formatMoodTimestamp', () => {
  it('writes the Swedish date and time as YYYY-MM-DD · HH:mm', () => {
    expect(formatMoodTimestamp('2026-12-01T23:30:00+00:00')).toBe('2026-12-02 · 00:30');
    expect(formatMoodTimestamp('2026-07-06T10:05:00Z')).toBe('2026-07-06 · 12:05');
  });

  it('keeps two logs on the same day apart by their time', () => {
    expect(formatMoodTimestamp('2026-12-02T07:00:00Z')).not.toBe(formatMoodTimestamp('2026-12-02T12:00:00Z'));
  });

  it('says so when the time cannot be read', () => {
    expect(formatMoodTimestamp('inte ett datum')).toBe('Okänd tid');
    expect(formatMoodTimestamp(undefined)).toBe('Okänd tid');
  });
});
