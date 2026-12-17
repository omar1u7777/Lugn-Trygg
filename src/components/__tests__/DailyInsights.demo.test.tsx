/**
 * Daily insights on the read-only demo account.
 *
 * Was: the demo account has no stored insights, so the tab asked the server to
 * generate some (POST /insights/generate). That is a write, and the demo
 * account is read-only: the server answered 403 DEMO_READ_ONLY before any
 * insight code ran (production log, 2026-12-17 21:37 UTC). The tab showed
 * "Kunde inte hämta insikter just nu. Försök igen.", and trying again sent the
 * same write and got the same answer.
 * Now: that answer is an intentional empty state that says the demo does not
 * create new insights, with no button that would only send the write again.
 * Any other failure is still an error.
 */
import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { I18nextProvider } from 'react-i18next';
import i18n from '../../i18n';
import { ApiError } from '../../api/errors';

vi.mock('../../api/insights', () => ({
  generateInsights: vi.fn(),
  getPendingInsights: vi.fn(),
  dismissInsight: vi.fn(),
  markInsightActionTaken: vi.fn(),
}));
vi.mock('../../services/analytics', () => ({ trackEvent: vi.fn() }));
vi.mock('../../utils/logger', () => ({ logger: { error: vi.fn(), debug: vi.fn(), warn: vi.fn() } }));

import DailyInsights from '../DailyInsights';
import { generateInsights, getPendingInsights } from '../../api/insights';

const renderInsights = () =>
  render(<I18nextProvider i18n={i18n}><MemoryRouter><DailyInsights userId="demo-user" /></MemoryRouter></I18nextProvider>);

const forbidden = (error: string) =>
  new ApiError('Request failed with status code 403', {
    status: 403,
    data: { success: false, error, message: 'The demo account is read-only' },
  });

describe('DailyInsights on the read-only demo account', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    void i18n.changeLanguage('sv');
    vi.mocked(getPendingInsights).mockResolvedValue([]);
  });

  it('shows an intentional empty state, not an error, when generating is refused as read-only', async () => {
    vi.mocked(generateInsights).mockRejectedValue(forbidden('DEMO_READ_ONLY'));

    renderInsights();

    expect(await screen.findByText('I demoläget skapas inga nya insikter')).toBeInTheDocument();
    expect(screen.queryByText('Kunde inte hämta insikter just nu. Försök igen.')).toBeNull();
    expect(screen.queryByRole('button', { name: /Försök igen|Generera insikter/ })).toBeNull();
    expect(generateInsights).toHaveBeenCalledTimes(1);
  });

  it('still says so when generating fails for any other reason', async () => {
    vi.mocked(generateInsights).mockRejectedValue(forbidden('CONSENT_REQUIRED'));

    renderInsights();

    await waitFor(() => expect(screen.getByText('Kunde inte hämta insikter just nu. Försök igen.')).toBeInTheDocument());
    expect(screen.queryByText('I demoläget skapas inga nya insikter')).toBeNull();
  });
});
