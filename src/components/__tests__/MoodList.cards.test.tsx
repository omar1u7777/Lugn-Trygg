/**
 * Every mood card says when, the same way, and can be removed.
 *
 * Cards showed "02 dec. 2026 08:00" from one formatter and other lists other
 * formats, so two logs on one day were hard to tell apart; the delete control
 * was a 24 px emoji with no visible word.
 */
import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { vi, describe, test, expect, beforeEach } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import MoodList from '../MoodList';
import { getAllMoods } from '../../api/mood';

// ── Mocks ──

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, fallback?: string) => fallback || key,
    i18n: { language: 'sv' },
  }),
}));

vi.mock('../../hooks/useAccessibility', () => ({
  useAccessibility: () => ({
    announceToScreenReader: () => {},
    isReducedMotion: false,
  }),
}));

vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { user_id: 'test-user-123', email: 'test@example.com' },
    token: 'test-token',
  }),
  AuthProvider: ({ children }: { children: React.ReactNode }) => children,
}));

vi.mock('../../contexts/SubscriptionContext', () => ({
  useSubscription: () => ({
    isPremium: false,
    plan: { limits: { historyDays: 7 } },
  }),
}));

vi.mock('../../services/analytics', () => ({
  analytics: {
    track: () => {},
    identify: () => {},
    page: () => {},
  },
}));

vi.mock('../../utils/logger', () => ({
  logger: {
    debug: () => {},
    error: () => {},
    warn: () => {},
    info: () => {},
  },
}));

const { apiDelete } = vi.hoisted(() => ({ apiDelete: vi.fn().mockResolvedValue({ data: { success: true } }) }));
vi.mock('../../api/api', () => ({ api: { delete: apiDelete } }));
vi.mock('../../api/mood', () => ({
  getAllMoods: vi.fn().mockResolvedValue([
    { id: 'm-2', mood_text: 'Glad', timestamp: '2026-12-02T12:00:00Z', sentiment: 'POSITIVE', score: 8 },
    { id: 'm-1', mood_text: 'Orolig', timestamp: '2026-12-02T07:00:00Z', sentiment: 'NEGATIVE', score: 3 },
  ]),
}));

describe('MoodList cards', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-02T15:00:00Z'));
  });

  test('show each log as YYYY-MM-DD · HH:mm in Swedish time', async () => {
    render(<BrowserRouter><MoodList inline /></BrowserRouter>);

    expect(await screen.findByText('2026-12-02 · 13:00')).toBeInTheDocument();
    expect(screen.getByText('2026-12-02 · 08:00')).toBeInTheDocument();
  });

  test('have a visible "Ta bort" button that deletes that log', async () => {
    render(<BrowserRouter><MoodList inline /></BrowserRouter>);
    const buttons = await screen.findAllByRole('button', { name: /^Ta bort/ });
    expect(buttons).toHaveLength(2);
    expect(buttons[0]).toHaveTextContent('Ta bort');

    fireEvent.click(buttons[1]!);
    const confirm = await screen.findByRole('button', { name: /^Ta bort humörloggen$/ });
    await act(async () => { fireEvent.click(confirm); });

    await waitFor(() => expect(apiDelete).toHaveBeenCalledWith(expect.stringMatching(/\/m-1$/)));
  });
});
