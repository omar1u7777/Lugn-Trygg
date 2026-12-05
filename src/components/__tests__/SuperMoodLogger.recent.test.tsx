/**
 * The logger's recent-mood cards use the shared format, score and delete label.
 *
 * They showed only HH:mm, read an older entry's 0.6 (the sentiment scale) as
 * "0.6/10", and the delete control said "Radera" as an icon with no text.
 */
import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { vi, describe, it, expect, beforeAll, beforeEach } from 'vitest';
import i18n from '../../i18n';
import sv from '../../i18n/locales/sv.json';
import { ApiError } from '../../api/errors';

const { logMoodMock, deleteMoodMock } = vi.hoisted(() => ({ logMoodMock: vi.fn(), deleteMoodMock: vi.fn().mockResolvedValue({}) }));

vi.mock('../../api/api', () => ({
  logMood: logMoodMock,
  getMoods: vi.fn().mockResolvedValue([
    { id: 'm-new', score: 8, mood_text: 'Glad', timestamp: '2026-12-02T12:00:00Z' },
    { id: 'm-old', score: 0.6, mood_text: 'Glad', timestamp: '2026-12-02T07:00:00Z' },
  ]),
  deleteMood: deleteMoodMock,
}));
vi.mock('../../api/client', () => ({ api: { post: vi.fn().mockResolvedValue({ data: {} }) } }));
vi.mock('../../utils/logger', () => ({
  logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() },
}));
vi.mock('../../services/analytics', () => ({ analytics: { track: vi.fn(), page: vi.fn(), identify: vi.fn() } }));
vi.mock('../../hooks/useAccessibility', () => ({
  useAccessibility: () => ({ announceToScreenReader: vi.fn() }),
}));
vi.mock('../../hooks/useAuth', () => ({
  default: () => ({ user: { user_id: 'user-1', email: 'test@example.com' } }),
}));
vi.mock('../../contexts/SubscriptionContext', () => ({
  useSubscription: () => ({ canLogMood: () => true, incrementMoodLog: vi.fn(), plan: { tier: 'free', limits: {} } }),
}));

import { SuperMoodLogger } from '../SuperMoodLogger';

describe('SuperMoodLogger recent moods', () => {
  beforeAll(async () => {
    await i18n.changeLanguage('sv');
  });

  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-02T15:00:00Z'));
  });

  const renderLogger = () => render(<I18nextProvider i18n={i18n}><SuperMoodLogger showRecentMoods /></I18nextProvider>);

  it('shows each log as YYYY-MM-DD · HH:mm', async () => {
    renderLogger();

    expect(await screen.findByText('2026-12-02 · 13:00')).toBeInTheDocument();
    expect(screen.getByText('2026-12-02 · 08:00')).toBeInTheDocument();
  });

  it('shows an older sentiment-scale entry on the 1-10 scale', async () => {
    renderLogger();

    expect(await screen.findByText('8.2/10')).toBeInTheDocument();
    expect(screen.queryByText('0.6/10')).toBeNull();
  });

  it('has a visible "Ta bort" on each card', async () => {
    renderLogger();
    const buttons = await screen.findAllByRole('button', { name: /^Ta bort/ });

    expect(buttons).toHaveLength(2);
    expect(buttons[0]).toHaveTextContent('Ta bort');
  });
});
