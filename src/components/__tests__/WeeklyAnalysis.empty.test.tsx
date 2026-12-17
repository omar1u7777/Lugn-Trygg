/**
 * Veckoanalys words an empty week in Swedish and prints no stray numbers.
 *
 * With no logs in the last seven days the page showed "Start logging your mood
 * to get personal insights! 0": the server's English sentence, and a 0 that
 * React printed because `confidence && …` renders the number when it is 0.
 */
import React from 'react';
import { render, screen } from '@testing-library/react';
import { vi, describe, it, expect } from 'vitest';

const { getWeeklyAnalysis } = vi.hoisted(() => ({ getWeeklyAnalysis: vi.fn() }));

vi.mock('../../api/api', () => ({ getWeeklyAnalysis }));
vi.mock('../../hooks/useAuth', () => ({ default: () => ({ user: { user_id: 'u1' } }) }));
vi.mock('../MoodAnalytics', () => ({ default: () => <div /> }));
vi.mock('react-i18next', () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

import WeeklyAnalysis from '../WeeklyAnalysis';

describe('WeeklyAnalysis with no logs this week', () => {
  it('prints no lone 0 and no English', async () => {
    getWeeklyAnalysis.mockResolvedValue({
      totalMoods: 0, totalLogged: 129, confidence: 0, fallback: true,
      insights: 'Start logging your mood to get personal insights!',
    });

    const { container } = render(<WeeklyAnalysis />);

    expect(await screen.findByText(/Inga humörloggar de senaste 7 dagarna/)).toBeInTheDocument();
    expect(screen.getByText(/129 loggar totalt/)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/Start logging|personal insights/);
    expect(container.textContent).not.toMatch(/(^|[^\d/,.])0$/m);
    expect(container.textContent).not.toContain('insights!0');
  });
});

/**
 * Was: the only time the server marks the weekly analysis as a fallback is a
 * week without logs, yet the page then said "Begränsad analys – AI-tjänsten är
 * tillfälligt begränsad". The demo account showed it in production once its
 * logs were more than seven days old: nothing was wrong with the AI.
 * Now: a week without logs says so, in that box, without blaming the AI. The
 * AI notice stays for a fallback that comes with logs.
 */
describe('WeeklyAnalysis when the week has no logs', () => {
  it('says there is no analysis yet and why, not that the AI is limited', async () => {
    getWeeklyAnalysis.mockResolvedValue({
      totalMoods: 0, totalLogged: 9, confidence: 0, fallback: true,
      insights: 'Inga humörloggar de senaste 7 dagarna. Du har 9 loggar totalt; logga idag för en ny veckoanalys.',
    });

    const { container } = render(<WeeklyAnalysis />);

    expect(await screen.findByText('Ingen veckoanalys än')).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/AI-tjänsten är tillfälligt begränsad|Begränsad analys/);
    expect(screen.getAllByText(/Inga humörloggar de senaste 7 dagarna/)).toHaveLength(1);
    expect(screen.getByText(/9 loggar totalt/)).toBeInTheDocument();
  });

  it('still says the AI is limited when a fallback comes with logs', async () => {
    getWeeklyAnalysis.mockResolvedValue({
      totalMoods: 4, confidence: 0, fallback: true, insights: 'Grundläggande trender.',
    });

    render(<WeeklyAnalysis />);

    expect(await screen.findByText('Begränsad analys')).toBeInTheDocument();
    expect(screen.getByText(/AI-tjänsten är tillfälligt begränsad/)).toBeInTheDocument();
  });
});

