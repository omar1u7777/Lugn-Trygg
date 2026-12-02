/**
 * Data Storytelling shows the same average and streak as every other view.
 *
 * It averaged `score || 0`, so an older entry stored on the sentiment scale
 * (score 0.6, or 0 with a sentiment beside it) counted as 0 and the same logs
 * averaged 3.2 here and 5.0 elsewhere. It now uses calculateMoodStats.
 */
import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi, describe, it, expect, beforeEach } from 'vitest';
import { calculateMoodStats } from '../../features/mood/moodStats';

const { MOODS } = vi.hoisted(() => ({ MOODS: [
  { id: 'a', score: 8, timestamp: '2026-12-02T08:00:00Z' },
  { id: 'b', score: 0.6, timestamp: '2026-12-01T08:00:00Z' },
  { id: 'c', score: 0, sentiment_score: 0.2, timestamp: '2026-11-30T08:00:00Z' },
  { id: 'd', score: 4, timestamp: '2026-11-27T08:00:00Z' },
] }));

vi.mock('../../api/api', () => ({
  getAllMoods: vi.fn().mockResolvedValue(MOODS),
  getWeeklyAnalysis: vi.fn().mockResolvedValue({}),
  getChatHistory: vi.fn().mockResolvedValue({ conversation: [] }),
}));
vi.mock('../../hooks/useAuth', () => ({ default: () => ({ user: { user_id: 'u1' } }) }));
vi.mock('../../hooks/useAccessibility', () => ({ useAccessibility: () => ({ announceToScreenReader: vi.fn() }) }));
vi.mock('../../services/analytics', () => ({ analytics: { track: vi.fn(), page: vi.fn() } }));
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));
vi.mock('react-i18next', () => ({ useTranslation: () => ({ t: (key: string, fallback?: string) => fallback ?? key }) }));

import StoryInsights from '../StoryInsights';

describe('StoryInsights summary', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-02T15:00:00Z'));
  });

  it('shows the shared average and streak', async () => {
    const expected = calculateMoodStats(MOODS, new Date('2026-12-02T15:00:00Z'));

    render(<MemoryRouter><StoryInsights /></MemoryRouter>);

    const average = await screen.findByText('Genomsnittligt humör');
    expect(average.previousElementSibling).toHaveTextContent(expected.average!.toFixed(1));
    expect(screen.getByText('Dagar i rad').previousElementSibling).toHaveTextContent(String(expected.streak));
    expect(expected.average).toBe(6.7);
  });
});
