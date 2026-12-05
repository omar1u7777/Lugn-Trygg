/**
 * Badges are counted once, from real activity, and labelled in Swedish.
 *
 * - The rewards header counted the server's badge list ("3 Upplåsta märken")
 *   while the badge page counted what it worked out itself ("4 Intjänade").
 * - "Dagboksdebut" read 0/1 for someone with ten journal entries: the
 *   journal count was hardcoded to 0.
 * - A completed badge showed "🔥 129 dagar", the number of mood logs.
 * - Rarity was shown as "common", "rare", "epic", the level as "Level 4".
 */
import React from 'react';
import { render, screen, within } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';

vi.mock('../../hooks/useAuth', () => ({ default: () => ({ user: { user_id: 'u1', email: 'a@b.se' } }) }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({ t: (key: string, fallback?: string) => fallback ?? key, i18n: { language: 'sv' } }),
}));
vi.mock('../../utils/logger', () => ({ logger: { error: vi.fn(), debug: vi.fn(), warn: vi.fn(), info: vi.fn() } }));

const { moods } = vi.hoisted(() => ({
  moods: Array.from({ length: 129 }, (_, i) => ({
    id: `m${i}`, score: 6, timestamp: new Date(Date.now() - i * 86400000).toISOString(),
  })),
}));

vi.mock('../../api/api', () => ({
  getAllMoods: vi.fn().mockResolvedValue(moods),
  getMoods: vi.fn().mockResolvedValue(moods),
  getUserRewards: vi.fn().mockResolvedValue({
    xp: 900, level: 4, progressXp: 0, neededXp: 100, progressPercent: 0,
    badges: ['first_mood', 'week_streak', 'mood_master'], achievements: [],
  }),
  getAchievements: vi.fn().mockResolvedValue([
    { id: 'first_mood', title: 'First Step', description: '', condition: { type: 'mood_count', value: 1 } },
    { id: 'journal_starter', title: 'Journal Starter', description: '', condition: { type: 'journal_count', value: 1 } },
    { id: 'mood_master', title: 'Mood Master', description: '', condition: { type: 'mood_count', value: 100 } },
    { id: 'meditation_guru', title: 'Meditation Guru', description: '', condition: { type: 'meditation_count', value: 10 } },
  ]),
  getRewardCatalog: vi.fn().mockResolvedValue([]),
  claimReward: vi.fn(),
  checkAchievements: vi.fn().mockResolvedValue(null),
}));
vi.mock('../../api/journaling', () => ({
  getJournalEntries: vi.fn().mockResolvedValue(Array.from({ length: 10 }, (_, i) => ({ id: `j${i}` }))),
}));
vi.mock('../../api/social', () => ({ getReferralStats: vi.fn().mockResolvedValue({ successfulReferrals: 0 }) }));
vi.mock('../WorldClassGamification', () => ({ default: () => <div /> }));

import BadgeDisplay from '../BadgeDisplay';
import RewardsHub from '../RewardsHub';

const card = async (title: string) => (await screen.findByText(title)).closest('[data-badge]') as HTMLElement;

describe('badges', () => {
  it('count the journal entries for Dagboksdebut', async () => {
    render(<BadgeDisplay />);

    expect(within(await card('Journal Starter')).getByText('Upplåst')).toBeInTheDocument();
  });

  it('say Upplåst on a completed badge, not a number of days', async () => {
    render(<BadgeDisplay />);
    const master = await card('Mood Master');

    expect(within(master).getByText('Upplåst')).toBeInTheDocument();
    expect(master.textContent).not.toMatch(/129/);
    expect(master.textContent).not.toMatch(/dagar|days/);
  });

  it('name rarity and level in Swedish', async () => {
    const { container } = render(<BadgeDisplay />);
    await card('Mood Master');

    expect(container.textContent).toMatch(/Vanlig/);
    expect(container.textContent).toMatch(/Episk|Sällsynt/);
    expect(container.textContent).not.toMatch(/\b(common|rare|epic|legendary)\b/);
    expect(container.textContent).not.toMatch(/Level|Next Level/);
  });

  it('count the same number of unlocked badges in the header as on the badge page', async () => {
    render(<RewardsHub />);

    const header = (await screen.findByText('Upplåsta märken')).previousElementSibling as HTMLElement;
    const unlocked = await screen.findAllByText('Upplåst');
    expect(header).toHaveTextContent(String(unlocked.length));
    expect(screen.queryByText(/^Level \d/)).toBeNull();
    expect(screen.getByText(/^Nivå \d+$/)).toBeInTheDocument();
  });
});
