import React from 'react';
import { useTranslation } from 'react-i18next';
import type { SortBy } from '../../hooks/useRecommendationFilters';

export interface RecommendationFiltersProps {
  searchTerm: string;
  onSearchTermChange: (term: string) => void;
  category: string;
  onCategoryChange: (category: string) => void;
  /** Includes 'all', which is shown first as "Alla Kategorier". */
  categories: string[];
  sortBy: SortBy;
  onSortByChange: (sortBy: SortBy) => void;
  sortLabel: string;
  hasActiveFilters: boolean;
  shownCount: number;
  totalCount: number;
  onReset: () => void;
}

/** Search, category and sort for the recommendations, with the result count. */
export const RecommendationFilters: React.FC<RecommendationFiltersProps> = ({
  searchTerm, onSearchTermChange, category, onCategoryChange, categories,
  sortBy, onSortByChange, sortLabel, hasActiveFilters, shownCount, totalCount, onReset,
}) => {
  const { t } = useTranslation();
  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4 sm:p-6 mb-6 sm:mb-8">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Search */}
        <div className="relative">
          <input
            type="text"
            placeholder={t('recommendations.searchPlaceholder')}
            value={searchTerm}
            onChange={(e) => onSearchTermChange(e.target.value)}
            aria-label={t('recommendations.searchPlaceholder')}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-primary-500 focus:border-transparent"
          />
          <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
            <svg className="h-5 w-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </div>
        </div>

        {/* Category Filter */}
        <select
          aria-label={t('recommendations.filter.category', 'Kategori')}
          value={category}
          onChange={(e) => onCategoryChange(e.target.value)}
          className="px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-primary-500 focus:border-transparent"
        >
          <option value="all">{t('recommendations.filter.allCategories', 'Alla Kategorier')}</option>
          {categories.filter(cat => cat !== 'all').map(category => (
            <option key={category} value={category}>{category}</option>
          ))}
        </select>

        {/* Sort */}
        <select
          aria-label={t('recommendations.filter.sort', 'Sortering')}
          value={sortBy}
          onChange={(e) => onSortByChange(e.target.value as SortBy)}
          className="px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-primary-500 focus:border-transparent"
        >
          <option value="rating">{t('recommendations.sort.rating', 'Sortera efter Betyg')}</option>
          <option value="duration">{t('recommendations.sort.duration', 'Sortera efter Längd')}</option>
          <option value="difficulty">{t('recommendations.sort.difficulty', 'Sortera efter Svårighetsgrad')}</option>
        </select>
      </div>

      {/* Results Count and Reset */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm text-gray-700 dark:text-gray-300" aria-live="polite">
          {t('recommendations.filter.showingCount', 'Visar {{shown}} av {{total}} rekommendationer', { shown: shownCount, total: totalCount })}
        </div>
        {hasActiveFilters && (
          <button
            onClick={onReset}
            className="text-sm font-medium text-primary-700 hover:text-primary-800 dark:text-primary-300 dark:hover:text-primary-200 underline"
          >
            {t('recommendations.filter.reset', 'Återställ filter')}
          </button>
        )}
      </div>

      {hasActiveFilters && (
        <div className="mt-3 flex flex-wrap gap-2">
          {searchTerm.trim() && (
            <span className="inline-flex items-center rounded-full bg-primary-50 dark:bg-primary-900/30 px-3 py-1 text-xs font-medium text-primary-700 dark:text-primary-300">
              {t('recommendations.filter.searchLabel', 'Sökning: {{term}}', { term: searchTerm.trim() })}
            </span>
          )}
          {category !== 'all' && (
            <span className="inline-flex items-center rounded-full bg-primary-50 dark:bg-primary-900/30 px-3 py-1 text-xs font-medium text-primary-700 dark:text-primary-300">
              {t('recommendations.filter.categoryLabel', 'Kategori: {{category}}', { category: category })}
            </span>
          )}
          {sortBy !== 'rating' && (
            <span className="inline-flex items-center rounded-full bg-primary-50 dark:bg-primary-900/30 px-3 py-1 text-xs font-medium text-primary-700 dark:text-primary-300">
              {t('recommendations.filter.sortLabel', 'Sortering: {{sort}}', { sort: sortLabel })}
            </span>
          )}
        </div>
      )}
    </div>
  );
};
