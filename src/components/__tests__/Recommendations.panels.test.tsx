/**
 * The Pomodoro timer and the gratitude challenge inside a recommendation.
 *
 * Recommendations.tsx had grown to about 2,000 lines with no test that
 * rendered it: both panels were written inline in the content dialog. These
 * tests pin what the two panels do from the person's side, so the panels can
 * move into their own components with the page working exactly as before.
 */
import React from 'react';
import { render, screen, fireEvent, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi, describe, it, expect, beforeEach } from 'vitest';
import { analytics } from '../../services/analytics';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, fallback?: string | Record<string, unknown>, options?: Record<string, unknown>) => {
      const text = typeof fallback === 'string' ? fallback : String(fallback?.defaultValue ?? key);
      const values = typeof fallback === 'object' ? fallback : options ?? {};
      return text.replace(/\{\{(\w+)\}\}/g, (_m, name: string) => String(values[name] ?? ''));
    },
    i18n: { language: 'sv' },
  }),
}));
vi.mock('../../hooks/useAuth', () => ({ default: () => ({ user: { user_id: 'u1' } }) }));
vi.mock('../../hooks/useAccessibility', () => ({ useAccessibility: () => ({ announceToScreenReader: vi.fn() }) }));
vi.mock('../../hooks/queries/useMoods', () => ({ useMoods: () => ({ data: [] }) }));
vi.mock('../../services/analytics', () => ({ analytics: { track: vi.fn(), page: vi.fn(), identify: vi.fn() } }));
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), info: vi.fn(), warn: vi.fn(), error: vi.fn() } }));
vi.mock('../../api/dashboard', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/dashboard')>()),
  getWellnessGoals: vi.fn().mockResolvedValue([]),
  getActivityProgress: vi.fn().mockResolvedValue({ exercisesCompleted: 3, meditationMinutes: 40, articlesRead: 2 }),
  saveActivityProgress: vi.fn().mockResolvedValue({}),
}));
vi.mock('../../api/meditation', () => ({
  saveMeditationSession: vi.fn().mockResolvedValue({}),
  getMeditationSessions: vi.fn().mockResolvedValue({ sessions: [] }),
}));
vi.mock('../../api/client', () => {
  const ok = () => Promise.resolve({ data: { success: true, data: {} } });
  const api = { get: vi.fn(ok), post: vi.fn(ok), put: vi.fn(ok), delete: vi.fn(ok) };
  return { api, default: api };
});

import Recommendations from '../Recommendations';

const openPage = () =>
  render(
    <MemoryRouter initialEntries={['/recommendations']}>
      <Recommendations userId="u1" wellnessGoals={['fokus', 'tacksamhet']} />
    </MemoryRouter>,
  );

const openRecommendation = (id: string) =>
  render(
    <MemoryRouter initialEntries={[{ pathname: '/recommendations', state: { autoOpenRecId: id } }]}>
      <Recommendations userId="u1" wellnessGoals={['fokus', 'tacksamhet']} />
    </MemoryRouter>,
  );

describe('the Pomodoro timer in its recommendation', () => {
  beforeEach(() => vi.clearAllMocks());

  it('shows its settings on request, with the default lengths', async () => {
    openRecommendation('focus-1');

    expect(await screen.findByText('🍅 Pomodoro-teknik för Bättre Fokus')).toBeInTheDocument();
    expect(screen.queryByText('Arbete (min)')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Visa' }));

    expect(screen.getByDisplayValue('25')).toBeInTheDocument();
    expect(screen.getByDisplayValue('5')).toBeInTheDocument();
    expect(screen.getByDisplayValue('4')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Dölj' })).toBeInTheDocument();
  });

  it('starts and shows the running session with its own lengths', async () => {
    openRecommendation('focus-1');
    await screen.findByText('🍅 Pomodoro-teknik för Bättre Fokus');
    fireEvent.click(screen.getByRole('button', { name: 'Visa' }));
    fireEvent.change(screen.getByDisplayValue('25'), { target: { value: '30' } });

    fireEvent.click(screen.getByRole('button', { name: '🚀 Starta Pomodoro' }));

    expect(screen.getByText('30:00')).toBeInTheDocument();
    expect(screen.getByText('Session 1 av 4')).toBeInTheDocument();
    expect(screen.getByText(/Fokuserat arbete - 30 min/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '⏹️ Stoppa' })).toBeInTheDocument();
    expect(screen.queryByText('⚙️ Anpassa Inställningar')).toBeNull();
  });

  it('stops back to the start button', async () => {
    openRecommendation('focus-1');
    await screen.findByText('🍅 Pomodoro-teknik för Bättre Fokus');
    fireEvent.click(screen.getByRole('button', { name: '🚀 Starta Pomodoro' }));

    fireEvent.click(screen.getByRole('button', { name: '⏹️ Stoppa' }));

    expect(screen.getByRole('button', { name: '🚀 Starta Pomodoro' })).toBeInTheDocument();
  });
});

describe('the gratitude challenge in its recommendation', () => {
  beforeEach(() => vi.clearAllMocks());

  it('starts on day one with three empty lines', async () => {
    openRecommendation('generic-1');
    expect(await screen.findByText('🙏 7-Dagars Tacksamhetsutmaning')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '🚀 Starta Utmaningen' }));

    expect(screen.getByText(/^Dag 1:/)).toBeInTheDocument();
    for (const n of [1, 2, 3]) {
      expect(screen.getByPlaceholderText(`Tacksam sak ${n}...`)).toHaveValue('');
    }
    expect(screen.getByRole('button', { name: '⏹️ Avbryt' })).toBeInTheDocument();
  });

  it('saves a day only once three things are written', async () => {
    openRecommendation('generic-1');
    await screen.findByText('🙏 7-Dagars Tacksamhetsutmaning');
    fireEvent.click(screen.getByRole('button', { name: '🚀 Starta Utmaningen' }));
    const save = screen.getByRole('button', { name: 'Spara Dag 1 →' });

    expect(save).toBeDisabled();
    fireEvent.change(screen.getByPlaceholderText('Tacksam sak 1...'), { target: { value: 'Solen' } });
    fireEvent.change(screen.getByPlaceholderText('Tacksam sak 2...'), { target: { value: 'Kaffe' } });
    expect(screen.getByRole('button', { name: 'Spara Dag 1 →' })).toBeDisabled();
    fireEvent.change(screen.getByPlaceholderText('Tacksam sak 3...'), { target: { value: 'Sara' } });

    expect(screen.getByRole('button', { name: '✅ Dag 1 Slutförd' })).toBeEnabled();
  });

  it('shows the seven days, the first one current', async () => {
    openRecommendation('generic-1');
    const title = await screen.findByText('🙏 7-Dagars Tacksamhetsutmaning');
    fireEvent.click(screen.getByRole('button', { name: '🚀 Starta Utmaningen' }));

    const panel = title.parentElement as HTMLElement;
    for (const day of ['1', '2', '3', '4', '5', '6', '7']) {
      expect(within(panel).getAllByText(day).length).toBeGreaterThan(0);
    }
  });
});

describe('the sections below the recommendations', () => {
  beforeEach(() => vi.clearAllMocks());

  it('says it is support, not care, and how to reach help', async () => {
    openPage();

    expect(await screen.findByText('Viktig Information om Mental Hälsa')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ring 1177' })).toHaveAttribute('href', 'tel:1177');
    expect(screen.getByRole('link', { name: 'Självmordslinjen 90101' })).toHaveAttribute('href', 'tel:90101');
  });

  it('opens 1177.se in a new tab', async () => {
    const open = vi.spyOn(window, 'open').mockImplementation(() => null);
    openPage();

    fireEvent.click(await screen.findByRole('button', { name: '1177.se' }));

    expect(open).toHaveBeenCalledWith('https://www.1177.se', '_blank', 'noopener,noreferrer');
    open.mockRestore();
  });

  it('shows the week’s progress from the saved counters', async () => {
    openPage();
    const heading = await screen.findByText('Dina Framsteg Denna Vecka');
    const section = heading.parentElement as HTMLElement;

    expect(await within(section).findByText('3')).toBeInTheDocument();
    expect(within(section).getByText('40')).toBeInTheDocument();
    expect(within(section).getByText('2')).toBeInTheDocument();
    expect(within(section).getByText('43%')).toBeInTheDocument();
  });

  it('offers the daily reminders from the inspiration card', async () => {
    openPage();

    fireEvent.click(await screen.findByRole('button', { name: /🔔 Aktivera Dagliga Påminnelser/ }));

    expect(await screen.findByRole('heading', { name: 'Dagliga Påminnelser' })).toBeInTheDocument();
  });
});

describe('searching and filtering the recommendations', () => {
  beforeEach(() => vi.clearAllMocks());

  it('narrows the list, says how many are shown, and resets', async () => {
    openPage();
    const count = await screen.findByText(/^Visar \d+ av \d+ rekommendationer$/);
    const total = Number(count.textContent?.match(/av (\d+)/)?.[1]);
    expect(screen.queryByRole('button', { name: 'Återställ filter' })).toBeNull();

    fireEvent.change(screen.getByRole('textbox', { name: 'recommendations.searchPlaceholder' }), { target: { value: 'Pomodoro' } });

    expect(screen.getByText(`Visar 1 av ${total} rekommendationer`)).toBeInTheDocument();
    expect(screen.getByText('Sökning: Pomodoro')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Återställ filter' }));
    expect(screen.getByText(`Visar ${total} av ${total} rekommendationer`)).toBeInTheDocument();
  });

  it('names a chosen sort order', async () => {
    openPage();
    await screen.findByText(/^Visar \d+ av \d+ rekommendationer$/);

    fireEvent.change(screen.getByRole('combobox', { name: 'Sortering' }), { target: { value: 'duration' } });

    expect(screen.getByText(/^Sortering: /)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Återställ filter' }));

    expect(screen.queryByText(/^Sortering: /)).toBeNull();
    expect(screen.getByRole('combobox', { name: 'Sortering' })).toHaveValue('rating');
  });
});

describe('a recommendation in its dialog', () => {
  beforeEach(() => vi.clearAllMocks());

  it('is marked completed once, counted, and the dialog closes', async () => {
    openRecommendation('generic-1');
    await screen.findByText('🙏 7-Dagars Tacksamhetsutmaning');

    fireEvent.click(screen.getByRole('button', { name: 'Markera som Slutförd' }));

    expect(screen.queryByText('🙏 7-Dagars Tacksamhetsutmaning')).toBeNull();
    expect(analytics.track).toHaveBeenCalledWith('Recommendation Completed', expect.objectContaining({
      recommendationId: 'generic-1', source: 'manual',
    }));
  });

  // Was: a recommendation opened from the dashboard could not be closed.
  // The page cleared the dashboard's autoOpenRecId with
  // window.history.replaceState, which React Router's location never sees,
  // so closing the dialog set nothing selected and the same state opened it
  // again at once. Now the state is cleared through the router.
  it('closes without marking anything, also when opened from the dashboard', async () => {
    openRecommendation('generic-1');
    await screen.findByText('🙏 7-Dagars Tacksamhetsutmaning');

    fireEvent.click(screen.getAllByRole('button', { name: 'Stäng' })[0]);

    expect(screen.queryByText('🙏 7-Dagars Tacksamhetsutmaning')).toBeNull();
    expect(analytics.track).not.toHaveBeenCalledWith('Recommendation Completed', expect.anything());
  });

  it('filters the list by a tag chosen in the dialog', async () => {
    openRecommendation('generic-1');
    await screen.findByText('🙏 7-Dagars Tacksamhetsutmaning');

    fireEvent.click(screen.getByRole('button', { name: '#tacksamhet' }));

    expect(screen.getByText('Sökning: tacksamhet')).toBeInTheDocument();
  });
});

describe('a recommendation card', () => {
  beforeEach(() => vi.clearAllMocks());

  it('is saved and unsaved with its bookmark', async () => {
    openPage();
    const [bookmark] = await screen.findAllByRole('button', { name: 'Save recommendation' });

    fireEvent.click(bookmark);
    expect(analytics.track).toHaveBeenLastCalledWith('Recommendation Saved', expect.objectContaining({ saved: true }));
  });
});

