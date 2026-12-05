import React, { Suspense, lazy, useCallback, useId } from 'react';
import { useSearchParams } from 'react-router-dom';
import useAuth from '../hooks/useAuth';
import { PremiumGate, type FeatureName } from './PremiumGate';
import { getUserId } from '../utils/authUserId';

const DailyInsights = lazy(() => import('./DailyInsights'));
const WeeklyAnalysis = lazy(() => import('./WeeklyAnalysis'));
const MoodAnalytics = lazy(() => import('./MoodAnalytics'));
const MoodForecastView = lazy(() => import('./MoodForecastView'));

export type AnalysisTabKey = 'dagliga' | 'vecka' | 'humor' | 'prognos';

interface AnalysisTab {
  key: AnalysisTabKey;
  label: string;
  /** Premium feature the tab sits behind, as its old page did. */
  feature?: FeatureName;
  featureTitle?: string;
  render: (userId: string) => React.ReactNode;
}

const DEFAULT_TAB: AnalysisTab = {
  key: 'dagliga', label: 'Dagliga insikter', render: (userId) => <DailyInsights userId={userId} />,
};

export const ANALYSIS_TABS: readonly AnalysisTab[] = [
  DEFAULT_TAB,
  { key: 'vecka', label: 'Veckoanalys', render: () => <WeeklyAnalysis /> },
  {
    key: 'humor', label: 'Humöranalys', feature: 'analytics', featureTitle: 'Analyser är en Premium-funktion',
    render: () => <MoodAnalytics embedded />,
  },
  {
    key: 'prognos', label: 'AI-prognos', feature: 'moodForecast', featureTitle: 'AI-prognoser är en Premium-funktion',
    render: () => <MoodForecastView />,
  },
];

export const TAB_PARAM = 'flik';

const findTab = (key: string | null): AnalysisTab =>
  ANALYSIS_TABS.find((tab) => tab.key === key) ?? DEFAULT_TAB;

/**
 * Analys & Insikter: the daily insights, weekly analysis, mood analytics and
 * forecast that used to be separate pages, as tabs of one page. The open tab
 * lives in the address (?flik=...), so links, reloads and the back button
 * keep it.
 */
const AnalysisHub: React.FC = () => {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const active = findTab(params.get(TAB_PARAM));
  const idPrefix = useId();
  const tabId = (key: AnalysisTabKey) => `${idPrefix}-tab-${key}`;
  const panelId = `${idPrefix}-panel`;

  const select = useCallback((key: AnalysisTabKey) => {
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.set(TAB_PARAM, key);
      return next;
    });
  }, [setParams]);

  const onKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>) => {
    const index = ANALYSIS_TABS.indexOf(active);
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = ANALYSIS_TABS[(index + step + ANALYSIS_TABS.length) % ANALYSIS_TABS.length] ?? DEFAULT_TAB;
    select(next.key);
    document.getElementById(tabId(next.key))?.focus();
  };

  const userId = getUserId(user);
  const content = userId
    ? active.render(userId)
    : <p className="text-slate-600 dark:text-slate-400">Logga in för att se din analys.</p>;

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">Analys &amp; Insikter</h1>

      <div role="tablist" aria-label="Analysvyer" className="flex gap-2 overflow-x-auto border-b border-slate-200 dark:border-slate-700">
        {ANALYSIS_TABS.map((tab) => {
          const selected = tab === active;
          return (
            <button
              key={tab.key}
              id={tabId(tab.key)}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={panelId}
              tabIndex={selected ? 0 : -1}
              onClick={() => select(tab.key)}
              onKeyDown={onKeyDown}
              className={`min-h-[44px] px-4 whitespace-nowrap text-sm font-semibold border-b-2 -mb-px transition-colors ${selected
                ? 'border-primary-600 text-primary-700 dark:text-primary-300'
                : 'border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'}`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div role="tabpanel" id={panelId} aria-labelledby={tabId(active.key)} tabIndex={0}>
        <Suspense fallback={<p className="text-slate-500">Laddar…</p>}>
          {active.feature
            ? <PremiumGate feature={active.feature} {...(active.featureTitle ? { title: active.featureTitle } : {})}>{content}</PremiumGate>
            : content}
        </Suspense>
      </div>
    </div>
  );
};

export default AnalysisHub;
