import React from 'react';
import { useTranslation } from 'react-i18next';
import { LightBulbIcon } from '@heroicons/react/24/outline';
import { CRISIS_NUMBERS, CRISIS_TEL } from '../../config/crisisResources';

/** The sections below the recommendations on /recommendations. */

/** That the app is support, not care, and the crisis numbers. */
export const CareDisclaimer: React.FC = () => {
  const { t } = useTranslation();
  return (
    <div className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-lg p-4 sm:p-6 mb-6 sm:mb-8">
      <div className="flex items-start gap-3">
        <div className="text-yellow-600 dark:text-yellow-400 text-xl">⚠️</div>
        <div>
          <h4 className="font-semibold text-yellow-800 dark:text-yellow-200 mb-2">
            {t('recommendations.disclaimer.title', 'Viktig Information om Mental Hälsa')}
          </h4>
          <p className="text-sm text-yellow-700 dark:text-yellow-300 mb-3">
            {t('recommendations.disclaimer.body', 'Detta är ett stödverktyg, inte en ersättning för professionell vård. Om du upplever allvarliga mentala hälsoproblem, kontakta en kvalificerad vårdgivare.')}
          </p>
          <div className="text-xs text-yellow-600 dark:text-yellow-400">
            <p className="mb-1">{t('recommendations.disclaimer.crisisNumber', { emergency: CRISIS_NUMBERS.emergency, healthcare: CRISIS_NUMBERS.healthcare })}</p>
            <p>{t('recommendations.disclaimer.suicideLine', { suicideLine: CRISIS_NUMBERS.suicideLine })}</p>
          </div>
        </div>
      </div>
    </div>
  );
};

export interface DailyInspirationProps {
  remindersEnabled: boolean;
  onOpenReminders: () => void;
}

/** A thought for the day, and the way to the daily reminders. */
export const DailyInspiration: React.FC<DailyInspirationProps> = ({ remindersEnabled, onOpenReminders }) => {
  const { t } = useTranslation();
  return (
    <div className="bg-linear-to-r from-purple-500 to-pink-500 text-white rounded-lg p-6 sm:p-8 text-center mb-6 sm:mb-8">
      <div className="flex justify-center mb-4">
        <LightBulbIcon className="w-12 h-12 sm:w-16 sm:h-16" aria-hidden="true" />
      </div>
      <h3 className="text-lg sm:text-xl font-semibold mb-3 sm:mb-4">
        {t('recommendations.inspiration.title', 'Dagens Inspiration')}
      </h3>
      <p className="text-sm sm:text-base mb-4 sm:mb-6 opacity-90 max-w-2xl mx-auto">
        {t('recommendations.inspiration.body', '"Små, konsekventa steg kan skapa positiva förändringar över tid. En studie från University College London visar att det i genomsnitt tar 66 dagar att skapa nya vanor, med en stor variation mellan individer (18-254 dagar). Varje dag är en möjlighet att lära sig mer om mental hälsa."')}
      </p>
      <button
        onClick={onOpenReminders}
        className="px-6 py-2.5 border-2 border-white text-white font-medium rounded-lg hover:bg-white hover:text-purple-600 transition-all duration-200 focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-purple-500 min-h-[44px]"
        title={t('recommendations.inspiration.configureTitle', 'Konfigurera dagliga påminnelser för mental hälsa')}
      >
        🔔 {remindersEnabled ? t('recommendations.inspiration.manageReminders', 'Hantera Dagliga Påminnelser') : t('recommendations.inspiration.enableReminders', 'Aktivera Dagliga Påminnelser')}
      </button>
    </div>
  );
};

export interface WeeklyProgressCounters {
  exercisesCompleted: number;
  meditationMinutes: number;
  articlesRead: number;
  weeklyGoalProgress: number;
}

/** This week's exercises, meditation minutes, articles and weekly goal. */
export const WeeklyProgress: React.FC<{ progress: WeeklyProgressCounters }> = ({ progress }) => {
  const { t } = useTranslation();
  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4 sm:p-6 mb-8">
      <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4 sm:mb-6">
        {t('recommendations.progress.title', 'Dina Framsteg Denna Vecka')}
      </h3>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
        <div className="text-center p-3 sm:p-4 bg-blue-50 dark:bg-blue-900/20 rounded-lg">
          <h4 className="text-2xl sm:text-3xl md:text-4xl font-bold text-blue-600 dark:text-blue-400 mb-1">
            {progress?.exercisesCompleted ?? 0}
          </h4>
          <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-400">
            {t('recommendations.progress.exercisesDone', 'Övningar Gjorda')}
          </p>
          <p className="text-xs text-gray-500 dark:text-gray-500 mt-1">
            {t('recommendations.progress.thisWeek', 'Denna vecka')}
          </p>
        </div>

        <div className="text-center p-3 sm:p-4 bg-green-50 dark:bg-green-900/20 rounded-lg">
          <h4 className="text-2xl sm:text-3xl md:text-4xl font-bold text-green-600 dark:text-green-400 mb-1">
            {progress?.meditationMinutes ?? 0}
          </h4>
          <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-400">
            {t('recommendations.progress.meditationMinutes', 'Minuter Meditation')}
          </p>
          <p className="text-xs text-gray-500 dark:text-gray-500 mt-1">
            {t('recommendations.progress.thisWeek', 'Denna vecka')}
          </p>
        </div>

        <div className="text-center p-3 sm:p-4 bg-purple-50 dark:bg-purple-900/20 rounded-lg">
          <h4 className="text-2xl sm:text-3xl md:text-4xl font-bold text-purple-600 dark:text-purple-400 mb-1">
            {progress?.articlesRead ?? 0}
          </h4>
          <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-400">
            {t('recommendations.progress.articlesRead', 'Artiklar Lästa')}
          </p>
          <p className="text-xs text-gray-500 dark:text-gray-500 mt-1">
            {t('recommendations.progress.thisWeek', 'Denna vecka')}
          </p>
        </div>

        <div className="text-center p-3 sm:p-4 bg-orange-50 dark:bg-orange-900/20 rounded-lg">
          <h4 className="text-2xl sm:text-3xl md:text-4xl font-bold text-orange-600 dark:text-orange-400 mb-1">
            {progress?.weeklyGoalProgress ? Math.round(progress.weeklyGoalProgress) : 0}%
          </h4>
          <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-400">
            {t('recommendations.progress.goalAchieved', 'Mål Uppnått')}
          </p>
          <p className="text-xs text-gray-500 dark:text-gray-500 mt-1">
            {t('recommendations.progress.weeklyGoal', 'Veckomål')}
          </p>
        </div>
      </div>
    </div>
  );
};

/** Where to find professional help, support lines and self-help. */
export const SupportResources: React.FC = () => {
  const { t } = useTranslation();
  return (
    <div className="bg-linear-to-r from-gray-50 to-gray-100 dark:from-gray-800 dark:to-gray-900 rounded-xl p-6 sm:p-8">
      <div className="text-center mb-8">
        <h3 className="text-2xl font-bold text-gray-900 dark:text-white mb-4">
          {t('recommendations.footer.title', 'Ytterligare Stöd & Resurser 🏥')}
        </h3>
        <p className="text-gray-600 dark:text-gray-400 max-w-2xl mx-auto">
          {t('recommendations.footer.subtitle', 'Förutom våra interaktiva övningar finns det många professionella resurser tillgängliga')}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Professional Help */}
        <div className="bg-white dark:bg-gray-800 rounded-lg p-6 border border-gray-200 dark:border-gray-700">
          <div className="text-center mb-4">
            <div className="text-4xl mb-2">👨‍⚕️</div>
            <h4 className="font-semibold text-gray-900 dark:text-white">{t('recommendations.footer.professionalHelp', 'Professionell Hjälp')}</h4>
          </div>
          <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-2">
            <li>{t('recommendations.footer.prof1', '• Psykolog eller psykoterapeut')}</li>
            <li>{t('recommendations.footer.prof2', '• Psykiatrisk vård vid behov')}</li>
            <li>{t('recommendations.footer.prof3', '• Krisintervention')}</li>
            <li>{t('recommendations.footer.prof4', '• KBT-terapi')}</li>
          </ul>
          <div className="mt-4 text-center">
            <a
              href="tel:1177"
              className="inline-block px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors"
            >
              {t('recommendations.footer.call1177', 'Ring 1177')}
            </a>
          </div>
        </div>

        {/* Community Support */}
        <div className="bg-white dark:bg-gray-800 rounded-lg p-6 border border-gray-200 dark:border-gray-700">
          <div className="text-center mb-4">
            <div className="text-4xl mb-2">🤝</div>
            <h4 className="font-semibold text-gray-900 dark:text-white">{t('recommendations.footer.community', 'Gemenskap & Stöd')}</h4>
          </div>
          <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-2">
            <li>{t('recommendations.footer.comm1', '• Självhjälpsgrupper')}</li>
            <li>{t('recommendations.footer.comm2', '• Online-forum')}</li>
            <li>{t('recommendations.footer.comm3', '• Stödlinjer')}</li>
            <li>{t('recommendations.footer.comm4', '• Anhörigstöd')}</li>
          </ul>
          <div className="mt-4 text-center">
            <a
              href={CRISIS_TEL.suicideLine}
              className="inline-block px-4 py-2 bg-green-600 hover:bg-green-700 text-white text-sm font-medium rounded-lg transition-colors"
            >
              {t('recommendations.footer.suicideLine', 'Självmordslinjen')} {CRISIS_NUMBERS.suicideLine}
            </a>
          </div>
        </div>

        {/* Self-Help Resources */}
        <div className="bg-white dark:bg-gray-800 rounded-lg p-6 border border-gray-200 dark:border-gray-700">
          <div className="text-center mb-4">
            <div className="text-4xl mb-2">📚</div>
            <h4 className="font-semibold text-gray-900 dark:text-white">{t('recommendations.footer.selfHelp', 'Självhjälp & Utbildning')}</h4>
          </div>
          <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-2">
            <li>{t('recommendations.footer.self1', '• Böcker om mental hälsa')}</li>
            <li>{t('recommendations.footer.self2', '• Online-kurser')}</li>
            <li>{t('recommendations.footer.self3', '• Mindfulness-appar')}</li>
            <li>{t('recommendations.footer.self4', '• Utbildningsmaterial')}</li>
          </ul>
          <div className="mt-4 text-center">
            <button
              onClick={() => window.open('https://www.1177.se', '_blank', 'noopener,noreferrer')}
              className="inline-block px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white text-sm font-medium rounded-lg transition-colors"
            >
              1177.se
            </button>
          </div>
        </div>
      </div>

      {/*
        A "Redo att ta nästa steg?" footer sat here with "Gå till dashboard"
        (the navigation already has it) and "Uppdatera dina mål", which only
        went to /wellness and left the person to find the goals card there
        (UI audit Dup-18). "Ändra mål" above opens the editor in place.
      */}
    </div>
  );
};
