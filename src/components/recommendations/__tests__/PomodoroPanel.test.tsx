/**
 * PomodoroPanel: the timer's view, moved out of Recommendations.tsx.
 *
 * It was written inline in a 2,000-line component and only reachable through
 * the whole page. As its own component it gets the timer's state and reports
 * what the person does; the timer itself stays in usePomodoro.
 */
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { vi, describe, it, expect } from 'vitest';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, fallback?: string, values?: Record<string, unknown>) =>
      (fallback ?? key).replace(/\{\{(\w+)\}\}/g, (_m, name: string) => String(values?.[name] ?? '')),
    i18n: { language: 'sv' },
  }),
}));

import { PomodoroPanel, type PomodoroPanelProps } from '../PomodoroPanel';

const props = (overrides: Partial<PomodoroPanelProps> = {}): PomodoroPanelProps => ({
  isActive: false,
  phase: 'work',
  timeLeft: 25 * 60,
  session: 1,
  workTime: 25,
  breakTime: 5,
  totalSessions: 4,
  history: [],
  onWorkTimeChange: vi.fn(),
  onBreakTimeChange: vi.fn(),
  onTotalSessionsChange: vi.fn(),
  onStart: vi.fn(),
  onStop: vi.fn(),
  onClose: vi.fn(),
  ...overrides,
});

describe('PomodoroPanel', () => {
  it('reports changed lengths, falling back to the defaults for an empty field', () => {
    const p = props();
    render(<PomodoroPanel {...p} />);
    fireEvent.click(screen.getByRole('button', { name: 'Visa' }));

    fireEvent.change(screen.getByDisplayValue('25'), { target: { value: '40' } });
    fireEvent.change(screen.getByDisplayValue('5'), { target: { value: '' } });
    fireEvent.change(screen.getByDisplayValue('4'), { target: { value: '6' } });

    expect(p.onWorkTimeChange).toHaveBeenCalledWith(40);
    expect(p.onBreakTimeChange).toHaveBeenCalledWith(5);
    expect(p.onTotalSessionsChange).toHaveBeenCalledWith(6);
  });

  it('shows a running break with the time left and the session', () => {
    render(<PomodoroPanel {...props({ isActive: true, phase: 'break', timeLeft: 150, session: 2 })} />);

    expect(screen.getByText('2:30')).toBeInTheDocument();
    expect(screen.getByText('Paus')).toBeInTheDocument();
    expect(screen.getByText('Session 2 av 4')).toBeInTheDocument();
    expect(screen.getByText(/Välförtjänt paus - 5 min/)).toBeInTheDocument();
  });

  it('draws the ring by how much of the phase has passed', () => {
    const { container } = render(<PomodoroPanel {...props({ isActive: true, timeLeft: 25 * 60 / 2 })} />);

    const ring = container.querySelectorAll('circle')[1];
    const full = 2 * Math.PI * 45;
    expect(parseFloat(ring.getAttribute('stroke-dashoffset') ?? '')).toBeCloseTo(full / 2, 3);
  });

  it('starts, stops, and closes when all sessions are done', () => {
    const idle = props();
    const { rerender } = render(<PomodoroPanel {...idle} />);
    fireEvent.click(screen.getByRole('button', { name: '🚀 Starta Pomodoro' }));
    expect(idle.onStart).toHaveBeenCalledTimes(1);

    const running = props({ isActive: true });
    rerender(<PomodoroPanel {...running} />);
    fireEvent.click(screen.getByRole('button', { name: '⏹️ Stoppa' }));
    expect(running.onStop).toHaveBeenCalledTimes(1);

    const done = props({ isActive: true, phase: 'completed' });
    rerender(<PomodoroPanel {...done} />);
    expect(screen.getByText('Grattis! Alla Pomodoro-sessioner slutförda!')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '🎉 Stäng' }));
    expect(done.onClose).toHaveBeenCalledTimes(1);
  });

  it('lists the five latest sessions', () => {
    const history = Array.from({ length: 7 }, (_, i) => ({
      date: `2026-12-11T0${i}:00:00Z`, sessionNumber: i + 1, workDuration: 25, type: 'work' as const,
    }));
    render(<PomodoroPanel {...props({ history })} />);

    expect(screen.getAllByText(/🍅 Session/)).toHaveLength(5);
  });
});
