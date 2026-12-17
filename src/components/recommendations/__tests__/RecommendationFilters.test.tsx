/**
 * RecommendationFilters: search, category, sort and the result count, moved
 * out of Recommendations.tsx. The filtering itself stays in
 * useRecommendationFilters; this shows it and reports changes.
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

import { RecommendationFilters, type RecommendationFiltersProps } from '../RecommendationFilters';

const props = (overrides: Partial<RecommendationFiltersProps> = {}): RecommendationFiltersProps => ({
  searchTerm: '',
  onSearchTermChange: vi.fn(),
  category: 'all',
  onCategoryChange: vi.fn(),
  categories: ['all', 'Stress', 'Fokus'],
  sortBy: 'rating',
  onSortByChange: vi.fn(),
  sortLabel: 'Betyg',
  hasActiveFilters: false,
  shownCount: 6,
  totalCount: 6,
  onReset: vi.fn(),
  ...overrides,
});

describe('RecommendationFilters', () => {
  it('reports search, category and sort changes', () => {
    const p = props();
    render(<RecommendationFilters {...p} />);

    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'sömn' } });
    fireEvent.change(screen.getByRole('combobox', { name: 'Kategori' }), { target: { value: 'Fokus' } });
    fireEvent.change(screen.getByRole('combobox', { name: 'Sortering' }), { target: { value: 'duration' } });

    expect(p.onSearchTermChange).toHaveBeenCalledWith('sömn');
    expect(p.onCategoryChange).toHaveBeenCalledWith('Fokus');
    expect(p.onSortByChange).toHaveBeenCalledWith('duration');
  });

  it('lists the categories once, with all of them first', () => {
    render(<RecommendationFilters {...props()} />);

    const options = Array.from(screen.getByRole('combobox', { name: 'Kategori' }).querySelectorAll('option'));
    expect(options.map((o) => o.textContent)).toEqual(['Alla Kategorier', 'Stress', 'Fokus']);
  });

  it('names the active filters and resets them', () => {
    const p = props({ searchTerm: ' sömn ', category: 'Stress', sortBy: 'duration', sortLabel: 'Längd', hasActiveFilters: true, shownCount: 2 });
    render(<RecommendationFilters {...p} />);

    expect(screen.getByText('Visar 2 av 6 rekommendationer')).toBeInTheDocument();
    expect(screen.getByText('Sökning: sömn')).toBeInTheDocument();
    expect(screen.getByText('Kategori: Stress')).toBeInTheDocument();
    expect(screen.getByText('Sortering: Längd')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Återställ filter' }));
    expect(p.onReset).toHaveBeenCalledTimes(1);
  });

  it('offers no reset without filters', () => {
    render(<RecommendationFilters {...props()} />);

    expect(screen.queryByRole('button', { name: 'Återställ filter' })).toBeNull();
  });
});
