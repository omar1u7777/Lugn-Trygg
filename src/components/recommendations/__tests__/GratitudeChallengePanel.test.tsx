/**
 * GratitudeChallengePanel: the seven-day challenge's view, moved out of
 * Recommendations.tsx.
 *
 * It was written inline in a 2,000-line component. As its own component it
 * gets the challenge state from useGratitude and reports what the person
 * does; saving and moving to the next day stay with the page.
 */
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { vi, describe, it, expect } from 'vitest';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, fallback?: string, values?: Record<string, unknown>) =>
      (fallback ?? key).replace(/\{\{(\w+)\}\}/g, (_m, name: string) => String(values?.[name] ?? '')),
  }),
}));

import { GratitudeChallengePanel, type GratitudeChallengePanelProps } from '../GratitudeChallengePanel';

const props = (overrides: Partial<GratitudeChallengePanelProps> = {}): GratitudeChallengePanelProps => ({
  isActive: true,
  day: 2,
  entries: { 1: ['Solen', 'Kaffe', 'Sara'] },
  isSaving: false,
  getPrompt: (day) => `Uppmaning ${day}`,
  onEntriesChange: vi.fn(),
  onStart: vi.fn(),
  onSaveDay: vi.fn(),
  onCancel: vi.fn(),
  ...overrides,
});

describe('GratitudeChallengePanel', () => {
  it('asks the day’s question and reports what is written on a line', () => {
    const p = props();
    render(<GratitudeChallengePanel {...p} />);

    expect(screen.getByText('Dag 2: Uppmaning 2')).toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText('Tacksam sak 2...'), { target: { value: 'Skogen' } });

    expect(p.onEntriesChange).toHaveBeenCalledWith({ 1: ['Solen', 'Kaffe', 'Sara'], 2: ['', 'Skogen', ''] });
  });

  it('shows earlier days, newest first, two lines each', () => {
    render(<GratitudeChallengePanel {...props({ day: 3, entries: { 1: ['a', 'b', 'c'], 2: ['d', 'e', 'f'] } })} />);

    const labels = screen.getAllByText(/^Dag [12]:$/).map((el) => el.textContent);
    expect(labels).toEqual(['Dag 2:', 'Dag 1:']);
    expect(screen.getAllByText('+1 till')).toHaveLength(2);
  });

  it('saves only with three lines written, and cancels', () => {
    const p = props({ entries: { 2: ['x', 'y', ''] } });
    const { rerender } = render(<GratitudeChallengePanel {...p} />);
    expect(screen.getByRole('button', { name: 'Spara Dag 2 →' })).toBeDisabled();

    const ready = props({ entries: { 2: ['x', 'y', 'z'] } });
    rerender(<GratitudeChallengePanel {...ready} />);
    fireEvent.click(screen.getByRole('button', { name: '✅ Dag 2 Slutförd' }));
    fireEvent.click(screen.getByRole('button', { name: '⏹️ Avbryt' }));

    expect(ready.onSaveDay).toHaveBeenCalledTimes(1);
    expect(ready.onCancel).toHaveBeenCalledTimes(1);
  });

  it('offers to start when no challenge is running', () => {
    const p = props({ isActive: false });
    render(<GratitudeChallengePanel {...p} />);

    fireEvent.click(screen.getByRole('button', { name: '🚀 Starta Utmaningen' }));
    expect(p.onStart).toHaveBeenCalledTimes(1);
    expect(screen.queryByPlaceholderText('Tacksam sak 1...')).toBeNull();
  });

  it('celebrates after the seventh day', () => {
    render(<GratitudeChallengePanel {...props({ day: 8 })} />);

    expect(screen.getByText('Grattis! Utmaningen är slutförd! 🌟')).toBeInTheDocument();
  });
});
