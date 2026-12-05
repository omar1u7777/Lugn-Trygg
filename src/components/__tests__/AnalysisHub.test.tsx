/**
 * One page for analysis and insights.
 *
 * Was: the same numbers lived on six pages (Dagliga insikter, Insikter,
 * Humöranalys, Avancerat humör, AI-prognos, Veckoanalys), each with its own
 * sidebar link, and /insights repeated three of the others inside its own tabs.
 * Now: /analys has one heading and four tabs; the tab is in the address
 * (?flik=...) so a link or a reload opens the same tab, and the premium tabs
 * keep their premium gate.
 */
import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import AnalysisHub from '../AnalysisHub';

const { mockUseAuth } = vi.hoisted(() => ({
  mockUseAuth: vi.fn((): { user: Record<string, string> | null } => ({ user: { user_id: 'u1' } })),
}));
vi.mock('../../hooks/useAuth', () => ({ default: mockUseAuth }));
vi.mock('../DailyInsights', () => ({ default: ({ userId }: { userId: string }) => <p>dagliga-innehåll {userId}</p> }));
vi.mock('../WeeklyAnalysis', () => ({ default: () => <p>vecka-innehåll</p> }));
vi.mock('../MoodAnalytics', () => ({
  default: ({ embedded }: { embedded?: boolean }) => <p>humör-innehåll {embedded ? 'inbäddad' : 'egen sida'}</p>,
}));
vi.mock('../MoodForecastView', () => ({ default: () => <p>prognos-innehåll</p> }));
vi.mock('../PremiumGate', () => ({
  PremiumGate: ({ feature, children }: { feature: string; children: React.ReactNode }) => (
    <div data-premium-feature={feature}>{children}</div>
  ),
}));

const Where = () => <output data-testid="where">{useLocation().search}</output>;

const renderAt = (url: string) =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path="/analys" element={<><AnalysisHub /><Where /></>} />
      </Routes>
    </MemoryRouter>,
  );

describe('AnalysisHub', () => {
  it('has one heading and the four tabs', () => {
    renderAt('/analys');
    expect(screen.getAllByRole('heading', { level: 1 }).map((h) => h.textContent)).toEqual(['Analys & Insikter']);
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual([
      'Dagliga insikter', 'Veckoanalys', 'Humöranalys', 'AI-prognos',
    ]);
  });

  it('opens the daily tab by default', async () => {
    renderAt('/analys');
    expect(screen.getByRole('tab', { name: 'Dagliga insikter' })).toHaveAttribute('aria-selected', 'true');
    expect(await screen.findByText('dagliga-innehåll u1')).toBeInTheDocument();
  });

  it('opens the tab named in the address', async () => {
    renderAt('/analys?flik=prognos');
    expect(screen.getByRole('tab', { name: 'AI-prognos' })).toHaveAttribute('aria-selected', 'true');
    expect(await screen.findByText('prognos-innehåll')).toBeInTheDocument();
    expect(screen.queryByText(/dagliga-innehåll/)).not.toBeInTheDocument();
  });

  it('gives the daily insights the user id, also when it is only a uid', async () => {
    mockUseAuth.mockReturnValueOnce({ user: { uid: 'uid-2' } });
    renderAt('/analys');
    expect(await screen.findByText('dagliga-innehåll uid-2')).toBeInTheDocument();
  });

  it('asks a signed-out visitor to log in', () => {
    mockUseAuth.mockReturnValueOnce({ user: null });
    renderAt('/analys');
    expect(screen.getByText('Logga in för att se din analys.')).toBeInTheDocument();
  });

  it('falls back to the daily tab for an unknown tab', () => {
    renderAt('/analys?flik=okand');
    expect(screen.getByRole('tab', { name: 'Dagliga insikter' })).toHaveAttribute('aria-selected', 'true');
  });

  it('writes the chosen tab into the address', async () => {
    renderAt('/analys');
    await userEvent.click(screen.getByRole('tab', { name: 'Veckoanalys' }));
    expect(screen.getByTestId('where')).toHaveTextContent('?flik=vecka');
    expect(await screen.findByText('vecka-innehåll')).toBeInTheDocument();
  });

  it('moves between tabs with the arrow keys, wrapping at the ends', async () => {
    renderAt('/analys');
    screen.getByRole('tab', { name: 'Dagliga insikter' }).focus();
    await userEvent.keyboard('{ArrowLeft}');
    expect(screen.getByRole('tab', { name: 'AI-prognos' })).toHaveFocus();
    expect(screen.getByTestId('where')).toHaveTextContent('?flik=prognos');
    await userEvent.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Dagliga insikter' })).toHaveAttribute('aria-selected', 'true');
  });

  it('keeps the premium gate on the premium tabs', async () => {
    renderAt('/analys?flik=humor');
    const panel = await screen.findByText(/humör-innehåll/);
    expect(panel).toHaveTextContent('inbäddad');
    expect(panel.closest('[data-premium-feature]')).toHaveAttribute('data-premium-feature', 'analytics');
    expect(screen.getByRole('tabpanel')).toHaveAttribute('aria-labelledby', screen.getByRole('tab', { name: 'Humöranalys' }).id);
  });
});
