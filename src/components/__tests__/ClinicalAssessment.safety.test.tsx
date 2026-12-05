/**
 * Assessment history in Swedish, and help offered the moment question 9 is answered.
 *
 * - History dates read "Nov 8, 2026, 12:49 AM": the locale was picked only
 *   for the exact language "sv", and the app runs as "sv-SE".
 * - The question-9 badge and its explanation ran together for a screen
 *   reader: "Fråga 9 besvaradDu svarade …".
 * - Help was shown only on the result, and the strongest message only at a
 *   score of 2 or more. Any answer above 0 on question 9 now shows 112 and
 *   Mind 90101 at once, with numbers that can be called.
 */
import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, within } from '@testing-library/react';
import '@testing-library/jest-dom';
import TestProviders from '../../utils/TestProviders';
import i18n from '../../i18n';
import { ClinicalAssessment } from '../ClinicalAssessment';
import * as clinicalApi from '../../api/clinical';

describe('ClinicalAssessment safety and Swedish', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('sv-SE');
    vi.spyOn(clinicalApi, 'getComprehensiveRisk').mockResolvedValue(null as never);
  });

  afterEach(async () => {
    vi.restoreAllMocks();
    await i18n.changeLanguage('sv');
  });

  const renderIt = () => render(<TestProviders><ClinicalAssessment /></TestProviders>);

  it('dates the history in Swedish', async () => {
    vi.spyOn(clinicalApi, 'getAssessmentHistory').mockResolvedValue({
      history: [{
        id: 'a1', type: 'phq9', total_score: 3, severity: 'minimal', timestamp: '2026-11-07T23:49:00Z',
        suicidal_ideation: true,
      }],
      total: 1,
    } as never);
    renderIt();

    fireEvent.click(await screen.findByRole('button', { name: 'Historik' }));

    const entry = await screen.findByText(/2026/);
    expect(entry.textContent).toMatch(/8 nov\.? 2026,? 00:49/);
    expect(entry.textContent).not.toMatch(/AM|PM|Nov /);
  });

  it('separates the question-9 badge from its explanation', async () => {
    vi.spyOn(clinicalApi, 'getAssessmentHistory').mockResolvedValue({
      history: [{ id: 'a1', type: 'phq9', total_score: 3, severity: 'minimal', timestamp: '2026-11-07T23:49:00Z', suicidal_ideation: true }],
      total: 1,
    } as never);
    renderIt();
    fireEvent.click(await screen.findByRole('button', { name: 'Historik' }));

    const badge = (await screen.findByText(/Fråga 9 besvarad/)).closest('span') as HTMLElement;
    expect(badge.textContent).toMatch(/Fråga 9 besvarad: Du svarade/);
  });

  it('shows 112 and Mind 90101 as soon as question 9 is answered above 0', async () => {
    vi.spyOn(clinicalApi, 'getAssessmentHistory').mockResolvedValue({ history: [], total: 0 } as never);
    renderIt();
    expect(screen.queryByRole('alert', { name: /Stöd direkt/ })).toBeNull();

    const question = (await screen.findByText(/^9\./)).closest('div') as HTMLElement;
    fireEvent.click(within(question).getAllByRole('button')[1]!);

    const banner = await screen.findByRole('alert', { name: /Stöd direkt/ });
    expect(within(banner).getByRole('link', { name: /112/ })).toHaveAttribute('href', 'tel:112');
    expect(within(banner).getByRole('link', { name: /90101/ })).toHaveAttribute('href', 'tel:90101');
  });

  it('shows no banner for an answer of 0 on question 9', async () => {
    vi.spyOn(clinicalApi, 'getAssessmentHistory').mockResolvedValue({ history: [], total: 0 } as never);
    renderIt();

    const question = (await screen.findByText(/^9\./)).closest('div') as HTMLElement;
    fireEvent.click(within(question).getAllByRole('button')[0]!);

    expect(screen.queryByRole('alert', { name: /Stöd direkt/ })).toBeNull();
  });
});
