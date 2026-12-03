/**
 * /social shows how many members there are, and says "inbjudningar".
 *
 * "Aktiva community-medlemmar" was the length of the XP top list, which is at
 * most 20, so everyone saw 20. And a card said "3 Referrals".
 */
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi } from 'vitest';

vi.mock('../../hooks/useAuth', () => ({ default: () => ({ user: { user_id: 'u1', email: 'a@b.se' } }) }));
vi.mock('../../api/api', () => ({
  getXPLeaderboard: vi.fn().mockResolvedValue(Array.from({ length: 20 }, (_, i) => ({ userId: `x${i}`, rank: i + 1 }))),
  getReferralStats: vi.fn().mockResolvedValue({ successfulReferrals: 3 }),
  getMoodTotal: vi.fn().mockResolvedValue(12),
  getCommunitySize: vi.fn().mockResolvedValue(137),
}));
vi.mock('../PeerSupportChat', () => ({ default: () => <div /> }));
vi.mock('../GroupChallenges', () => ({ default: () => <div /> }));
vi.mock('../Leaderboard', () => ({ default: () => <div /> }));
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, opts?: Record<string, unknown>) => (key === 'social.partOfUsers' ? `En del av ${opts?.count} användare` : key),
    i18n: { language: 'sv' },
  }),
}));

import SocialHub from '../SocialHub';

describe('SocialHub community', () => {
  it('counts the members, not the top list', async () => {
    render(<MemoryRouter><SocialHub /></MemoryRouter>);

    expect(await screen.findByText('137')).toBeInTheDocument();
    expect(screen.queryByText('20')).toBeNull();
  });

  it('says inbjudningar, not Referrals', async () => {
    const { container } = render(<MemoryRouter><SocialHub /></MemoryRouter>);
    await screen.findByText('137');
    fireEvent.click(screen.getAllByText('social.tabs.shareAchievements')[0]!);

    expect(await screen.findByText(/3 lyckade inbjudningar/)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/Referrals/);
  });
});
