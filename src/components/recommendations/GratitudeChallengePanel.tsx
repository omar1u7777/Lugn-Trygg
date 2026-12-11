import React from 'react';
import { useTranslation } from 'react-i18next';

export interface GratitudeChallengePanelProps {
  isActive: boolean;
  /** 1-7 while running; 8 once the seventh day is saved. */
  day: number;
  /** What the person wrote, by day. */
  entries: Record<number, string[]>;
  isSaving: boolean;
  /** The day's question; undefined past the seventh day. */
  getPrompt: (day: number) => string | undefined;
  onEntriesChange: (entries: Record<number, string[]>) => void;
  onStart: () => void;
  /** Save today's lines and move to the next day. */
  onSaveDay: () => void;
  onCancel: () => void;
}

/**
 * The seven-day gratitude challenge's view inside its recommendation. The
 * challenge itself is useGratitude.
 */
export const GratitudeChallengePanel: React.FC<GratitudeChallengePanelProps> = ({
  isActive, day, entries, isSaving, getPrompt, onEntriesChange, onStart, onSaveDay, onCancel,
}) => {
  const { t } = useTranslation();

  return (
    <div className="bg-linear-to-br from-orange-50 to-yellow-100 dark:from-orange-900/20 dark:to-yellow-900/20 rounded-lg p-6 mb-4 border-2 border-orange-200 dark:border-orange-800">
      <h3 className="font-semibold text-gray-900 dark:text-white mb-4 text-center">
        {t('recommendations.gratitude.title', '🙏 7-Dagars Tacksamhetsutmaning')}
      </h3>

      <p className="text-sm text-gray-600 dark:text-gray-400 mb-6 text-center">
        {t('recommendations.gratitude.description', 'Utveckla en mer positiv syn genom att skriva ner tre saker du är tacksam för varje dag.')}
      </p>

      {/* Progress Indicator */}
      <div className="flex justify-center mb-6">
        <div className="flex items-center space-x-1">
          {Array.from({ length: 7 }, (_, i) => (
            <div
              key={i + 1}
              className={`w-8 h-8 rounded-full flex items-center justify-center text-sm transition-all duration-300 ${i + 1 <= day && (entries[i + 1]?.length || 0) >= 3
                ? 'bg-green-500 text-white shadow-lg'
                : i + 1 === day && isActive
                  ? 'bg-orange-500 text-white animate-pulse shadow-lg'
                  : 'bg-gray-300 dark:bg-gray-600 text-gray-600 dark:text-gray-300'
                } `}
            >
              {i + 1}
            </div>
          ))}
        </div>
      </div>

      {/* Daily Gratitude Entry */}
      {isActive && (
        <div className="space-y-4">
          <div className="text-center">
            <h4 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">
              {t('recommendations.gratitude.day', 'Dag {{day}}: {{prompt}}', { day: day, prompt: getPrompt(day) })}
            </h4>
            <p className="text-sm text-gray-600 dark:text-gray-400">
              {t('recommendations.gratitude.writeThree', 'Skriv ner minst 3 saker du är tacksam för idag')}
            </p>
          </div>

          {/* Gratitude Input */}
          <div className="space-y-3">
            {[0, 1, 2].map((index) => (
              <div key={index} className="relative">
                <input
                  type="text"
                  placeholder={t('recommendations.gratitude.placeholder', 'Tacksam sak {{index}}...', { index: index + 1 })}
                  value={entries[day]?.[index] || ''}
                  onChange={(e) => {
                    const currentEntries = entries[day] || ['', '', ''];
                    currentEntries[index] = e.target.value;
                    onEntriesChange({
                      ...entries,
                      [day]: currentEntries
                    });
                  }}
                  className="w-full p-3 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-orange-500 focus:border-transparent"
                />
                {entries[day]?.[index] && (
                  <div className="absolute right-3 top-3 text-green-500">
                    ✓
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Previous Days Summary */}
          {Object.keys(entries).length > 0 && (
            <div className="bg-white dark:bg-gray-800 rounded-lg p-4">
              <h5 className="font-semibold text-gray-900 dark:text-white mb-2">
                {t('recommendations.gratitude.previousDays', 'Dina tidigare dagar:')}
              </h5>
              <div className="space-y-2 max-h-32 overflow-y-auto">
                {Object.entries(entries)
                  .filter(([entryDay]) => parseInt(entryDay) < day)
                  .sort(([a], [b]) => parseInt(b) - parseInt(a))
                  .slice(0, 3)
                  .map(([entryDay, dayEntries]) => (
                    <div key={entryDay} className="text-sm">
                      <span className="font-medium text-orange-600 dark:text-orange-400">
                        {t('recommendations.gratitude.dayLabel', 'Dag {{day}}:', { day: entryDay })}
                      </span>
                      <ul className="ml-4 mt-1 space-y-1">
                        {dayEntries.slice(0, 2).map((entry, i) => (
                          <li key={i} className="text-gray-600 dark:text-gray-400">
                            • {entry}
                          </li>
                        ))}
                        {dayEntries.length > 2 && (
                          <li className="text-gray-500 dark:text-gray-500 text-xs">
                            {t('recommendations.gratitude.more', '+{{count}} till', { count: dayEntries.length - 2 })}
                          </li>
                        )}
                      </ul>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {/* Encouragement */}
          <div className="bg-orange-50 dark:bg-orange-900/20 p-4 rounded-lg">
            <p className="text-sm text-orange-700 dark:text-orange-300 text-center">
              {t('recommendations.gratitude.remember', '💡 Kom ihåg: Tacksamhet förändrar hur vi ser på världen. Även små saker kan göra stor skillnad!')}
            </p>
          </div>
        </div>
      )}

      {/* Control Buttons */}
      <div className="flex justify-center gap-3 mt-6">
        {!isActive ? (
          <button
            onClick={onStart}
            className="px-6 py-3 bg-orange-600 hover:bg-orange-700 text-white font-medium rounded-lg transition-colors"
          >
            {t('recommendations.gratitude.startChallenge', '🚀 Starta Utmaningen')}
          </button>
        ) : (
          <>
            <button
              onClick={onSaveDay}
              className="px-6 py-3 bg-orange-600 hover:bg-orange-700 disabled:bg-orange-400 text-white font-medium rounded-lg transition-colors disabled:cursor-not-allowed"
              disabled={(entries[day] || []).filter(e => e.trim()).length < 3 || isSaving}
            >
              {isSaving ? t('recommendations.gratitude.saving', '💾 Sparar...') :
                (entries[day] && entries[day].filter(e => e.trim()).length >= 3) ?
                  t('recommendations.gratitude.dayComplete', '✅ Dag {{day}} Slutförd', { day: day }) :
                  (day < 7 ? t('recommendations.gratitude.saveDay', 'Spara Dag {{day}} →', { day: day }) : t('recommendations.gratitude.finishChallenge', '🎉 Slutför Utmaningen'))}
            </button>
            <button
              onClick={onCancel}
              className="px-6 py-3 bg-red-600 hover:bg-red-700 text-white font-medium rounded-lg transition-colors"
            >
              {t('recommendations.gratitude.cancel', '⏹️ Avbryt')}
            </button>
          </>
        )}
      </div>

      {/* Challenge Complete Celebration */}
      {day > 7 && (
        <div className="text-center mt-6">
          <div className="text-6xl mb-4">🎉</div>
          <h4 className="text-xl font-bold text-green-600 dark:text-green-400 mb-2">
            {t('recommendations.gratitude.congratsTitle', 'Grattis! Utmaningen är slutförd! 🌟')}
          </h4>
          <p className="text-gray-700 dark:text-gray-300">
            {t('recommendations.gratitude.congratsBody', 'Du har framgångsrikt genomfört 7 dagar av tacksamhetspraxis. Detta är ett viktigt steg mot bättre mental hälsa!')}
          </p>
        </div>
      )}
    </div>
  );
};
