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
