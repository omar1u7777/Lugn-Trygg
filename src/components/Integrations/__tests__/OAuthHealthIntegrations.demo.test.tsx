/**
 * Without OAuth credentials on the server, Anslut shows a labelled demo instead of an error.
 *
 * The server answers 503 when a provider has no credentials, and the page
 * showed the server's English sentence about the .env file. It now shows a
 * simulated sync, marked "Simulerad demo-synk", built in the browser and
 * stored nowhere. "Analysera nu" answers in Swedish.
 */
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ApiError } from '../../../api/errors';

const { service, analyze } = vi.hoisted(() => ({
  service: {
    getSupportedProviders: vi.fn(() => [{ id: 'google_fit', name: 'Google Fit', icon: '🏃', description: 'd', scopes: [] }]),
    checkAllStatuses: vi.fn().mockResolvedValue(new Map()),
    connectProvider: vi.fn(),
    disconnect: vi.fn(),
    syncHealthData: vi.fn(),
  },
  analyze: vi.fn(),
}));

vi.mock('../../../services/oauthHealthService', () => ({ default: service }));
vi.mock('../../../api/integrations', () => ({ analyzeHealthMoodPatterns: analyze }));
vi.mock('../../../contexts/AuthContext', () => ({ useAuth: () => ({ user: { user_id: 'u1' } }) }));
vi.mock('../SyncHistory', () => ({ default: () => <div /> }));
vi.mock('../../Charts/LazyChartWrapper', () => ({ LazyHealthDataCharts: () => <div /> }));
vi.mock('../../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, fallback?: string | { defaultValue?: string }, opts?: Record<string, string>) => {
      const text = typeof fallback === 'string' ? fallback : fallback?.defaultValue ?? key;
      return text.replace(/{{(\w+)}}/g, (_m, name: string) => opts?.[name] ?? '');
    },
  }),
}));

import OAuthHealthIntegrations from '../OAuthHealthIntegrations';

const notConfigured = () => new ApiError('OAuth not configured for google_fit. Please configure OAuth credentials in .env file', {
  status: 503, data: { success: false, error: 'OAUTH_NOT_CONFIGURED', message: 'OAuth not configured' },
});

describe('health integrations without credentials', () => {
  beforeEach(() => vi.clearAllMocks());

  it('show a labelled demo sync instead of an error', async () => {
    service.connectProvider.mockRejectedValue(notConfigured());
    render(<OAuthHealthIntegrations />);

    fireEvent.click(await screen.findByRole('button', { name: /Anslut/ }));

    expect(await screen.findByText('Simulerad demo-synk')).toBeInTheDocument();
    const demo = screen.getByRole('region', { name: 'Simulerad demo-synk' });
    expect(demo.querySelectorAll('tbody tr')).toHaveLength(7);
    expect(demo.textContent).toMatch(/Steg/);
    expect(demo.textContent).toMatch(/Sömn/);
    expect(document.body.textContent).not.toMatch(/\.env|OAuth not configured/);
  });

  it('analyse the demo data in Swedish when it is shown', async () => {
    service.connectProvider.mockRejectedValue(notConfigured());
    analyze.mockResolvedValue({ status: 'insufficient_data', message: 'Need at least 3 days of data' });
    render(<OAuthHealthIntegrations />);
    fireEvent.click(await screen.findByRole('button', { name: /Anslut/ }));
    await screen.findByText('Simulerad demo-synk');

    fireEvent.click(screen.getByRole('button', { name: /Analysera nu/ }));

    expect(await screen.findByText(/Demoanalys/)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Not enough data|Need at least/);
  });

  it('say in Swedish when there is not enough real data', async () => {
    analyze.mockResolvedValue({ status: 'insufficient_data', message: 'Need at least 3 days of data' });
    render(<OAuthHealthIntegrations />);

    fireEvent.click(await screen.findByRole('button', { name: /Analysera nu/ }));

    expect(await screen.findByText(/inte tillräckligt med hälsodata/)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Not enough data|Need at least/);
  });
});
