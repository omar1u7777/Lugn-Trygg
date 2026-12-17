/**
 * The four sections below the recommendations, moved out of
 * Recommendations.tsx: the care disclaimer, the daily inspiration, the week's
 * progress and the support resources. Each was written inline in a
 * 2,000-line component; as components they take only what they show.
 */
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { vi, describe, it, expect } from 'vitest';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, fallback?: string | Record<string, unknown>) =>
      typeof fallback === 'string' ? fallback : key,
  }),
}));

import { CareDisclaimer, DailyInspiration, WeeklyProgress, SupportResources } from '../PageSections';

describe('CareDisclaimer', () => {
  it('says the app is support, not care', () => {
    render(<CareDisclaimer />);
    expect(screen.getByRole('heading', { name: 'Viktig Information om Mental Hälsa' })).toBeInTheDocument();
  });
});

describe('DailyInspiration', () => {
  it('offers to turn reminders on, or to manage them once on', () => {
    const onOpenReminders = vi.fn();
    const { rerender } = render(<DailyInspiration remindersEnabled={false} onOpenReminders={onOpenReminders} />);

    fireEvent.click(screen.getByRole('button', { name: /Aktivera Dagliga Påminnelser/ }));
    expect(onOpenReminders).toHaveBeenCalledTimes(1);

    rerender(<DailyInspiration remindersEnabled onOpenReminders={onOpenReminders} />);
    expect(screen.getByRole('button', { name: /Hantera Dagliga Påminnelser/ })).toBeInTheDocument();
  });
});

describe('WeeklyProgress', () => {
  it('shows the counters and the rounded weekly goal', () => {
    render(<WeeklyProgress progress={{ exercisesCompleted: 3, meditationMinutes: 40, articlesRead: 2, weeklyGoalProgress: 42.86 }} />);

    expect(screen.getByText('3')).toBeInTheDocument();
    expect(screen.getByText('40')).toBeInTheDocument();
    expect(screen.getByText('2')).toBeInTheDocument();
    expect(screen.getByText('43%')).toBeInTheDocument();
  });

  it('shows zeros before anything is done', () => {
    render(<WeeklyProgress progress={{ exercisesCompleted: 0, meditationMinutes: 0, articlesRead: 0, weeklyGoalProgress: 0 }} />);

    expect(screen.getAllByText('0')).toHaveLength(3);
    expect(screen.getByText('0%')).toBeInTheDocument();
  });
});

describe('SupportResources', () => {
  it('links to 1177 and the suicide line, and opens 1177.se in a new tab', () => {
    const open = vi.spyOn(window, 'open').mockImplementation(() => null);
    render(<SupportResources />);

    expect(screen.getByRole('link', { name: 'Ring 1177' })).toHaveAttribute('href', 'tel:1177');
    expect(screen.getByRole('link', { name: 'Självmordslinjen 90101' })).toHaveAttribute('href', 'tel:90101');
    fireEvent.click(screen.getByRole('button', { name: '1177.se' }));
    expect(open).toHaveBeenCalledWith('https://www.1177.se', '_blank', 'noopener,noreferrer');
    open.mockRestore();
  });
});
