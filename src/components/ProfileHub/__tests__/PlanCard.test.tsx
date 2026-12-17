/**
 * PlanCard: the plan and today's use on /profile, moved out of ProfileHub.tsx.
 * It takes the subscription as the page reads it and offers the upgrade only
 * to the free plan.
 */
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { vi, describe, it, expect } from 'vitest';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => ({
      'profileHub.premiumMember': 'Premium-medlem',
      'profileHub.trial': 'Provperiod',
      'profileHub.freePlan': 'Gratis-plan',
      'profileHub.unlimitedAccess': 'Obegränsad tillgång',
      'profileHub.upgradeToPremium': 'Uppgradera till Premium',
    }[key] ?? key),
  }),
}));

import { PlanCard, type PlanCardProps } from '../PlanCard';

const props = (overrides: Partial<PlanCardProps> = {}): PlanCardProps => ({
  isPremium: false,
  isTrial: false,
  limits: { moodLogsPerDay: 5, chatMessagesPerDay: 10, historyDays: 7 },
  usage: { moodLogs: 2, chatMessages: 15 },
  remainingMoodLogs: 3,
  remainingMessages: -5,
  onUpgrade: vi.fn(),
  ...overrides,
});

describe('PlanCard', () => {
  it("shows the free plan's remaining use and today's use against the limits", () => {
    const { container } = render(<PlanCard {...props()} />);

    expect(screen.getByText('🆓 Gratis-plan')).toBeInTheDocument();
    expect(screen.getByText('3 humörloggningar kvar idag • -5 chattmeddelanden kvar')).toBeInTheDocument();
    expect(screen.getByText('2/5')).toBeInTheDocument();
    expect(screen.getByText('15/10')).toBeInTheDocument();
    expect(screen.getByText('7 dagar')).toBeInTheDocument();
    const bars = Array.from(container.querySelectorAll<HTMLElement>('.h-2.rounded-full.transition-all'));
    expect(bars.map((bar) => bar.style.width)).toEqual(['40%', '100%', '100%']);
  });

  it('offers the free plan the upgrade', () => {
    const p = props();
    render(<PlanCard {...p} />);

    fireEvent.click(screen.getByRole('button', { name: 'Uppgradera till Premium' }));

    expect(p.onUpgrade).toHaveBeenCalledTimes(1);
  });

  it.each([
    ['premium', { isPremium: true }, '⭐ Premium-medlem'],
    ['a trial', { isTrial: true }, '🎁 Provperiod'],
  ])('gives %s unlimited access and no upgrade or usage', (_name, overrides, title) => {
    render(<PlanCard {...props(overrides)} />);

    expect(screen.getByText(title)).toBeInTheDocument();
    expect(screen.getByText('Obegränsad tillgång')).toBeInTheDocument();
    expect(screen.queryByRole('button')).toBeNull();
    expect(screen.queryByText('2/5')).toBeNull();
  });

  it('shows an unlimited history as ∞', () => {
    render(<PlanCard {...props({ limits: { moodLogsPerDay: 5, chatMessagesPerDay: 10, historyDays: -1 } })} />);

    expect(screen.getByText('∞')).toBeInTheDocument();
  });
});
