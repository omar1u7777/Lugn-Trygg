import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatPomodoroTime } from '../../hooks/usePomodoro';

export interface PomodoroHistoryEntry {
  date: string;
  sessionNumber: number;
  workDuration?: number;
  breakDuration?: number;
  type: 'work' | 'break';
}

export interface PomodoroPanelProps {
  isActive: boolean;
  phase: 'work' | 'break' | 'completed';
  /** Seconds left in the current phase. */
  timeLeft: number;
  session: number;
  /** Minutes. */
  workTime: number;
  /** Minutes. */
  breakTime: number;
  totalSessions: number;
  history: PomodoroHistoryEntry[];
  onWorkTimeChange: (minutes: number) => void;
  onBreakTimeChange: (minutes: number) => void;
  onTotalSessionsChange: (sessions: number) => void;
  onStart: () => void;
  onStop: () => void;
  onClose: () => void;
}

/**
 * The Pomodoro timer's view inside its recommendation: settings, the running
 * phase, recent sessions and the controls. The timer itself is usePomodoro.
 */
export const PomodoroPanel: React.FC<PomodoroPanelProps> = ({
  isActive, phase, timeLeft, session, workTime, breakTime, totalSessions, history,
  onWorkTimeChange, onBreakTimeChange, onTotalSessionsChange, onStart, onStop, onClose,
}) => {
  const { t, i18n } = useTranslation();
  const [settingsOpen, setSettingsOpen] = useState(false);

  const phaseSeconds = phase === 'work' ? workTime * 60 : breakTime * 60;
  const progress = phaseSeconds > 0 ? ((phaseSeconds - timeLeft) / phaseSeconds) * 100 : 0;

  return (
    <div className="bg-linear-to-br from-red-50 to-orange-100 dark:from-red-900/20 dark:to-orange-900/20 rounded-lg p-6 mb-4 border-2 border-red-200 dark:border-red-800">
      <h3 className="font-semibold text-gray-900 dark:text-white mb-4 text-center">
        {t('recommendations.pomodoro.title', '🍅 Pomodoro-teknik för Bättre Fokus')}
      </h3>

      <p className="text-sm text-gray-600 dark:text-gray-400 mb-6 text-center">
        {t('recommendations.pomodoro.description', 'Strukturerad arbetsmetod: 25 minuter fokuserat arbete följt av 5 minuters paus för maximal produktivitet.')}
      </p>

      {/* Settings Panel */}
      {!isActive && (
        <div className="bg-white dark:bg-gray-800 rounded-lg p-4 mb-6">
          <div className="flex items-center justify-between mb-3">
            <h4 className="text-sm font-semibold text-gray-900 dark:text-white">
              {t('recommendations.pomodoro.customizeSettings', '⚙️ Anpassa Inställningar')}
            </h4>
            <button
              onClick={() => setSettingsOpen(!settingsOpen)}
              className="text-xs text-blue-600 hover:text-blue-700 dark:text-blue-400"
            >
              {settingsOpen ? t('recommendations.pomodoro.hide', 'Dölj') : t('recommendations.pomodoro.show', 'Visa')}
            </button>
          </div>

          {settingsOpen && (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
                    {t('recommendations.pomodoro.workMin', 'Arbete (min)')}
                  </label>
                  <input
                    type="number"
                    min="5"
                    max="60"
                    value={workTime}
                    onChange={(e) => onWorkTimeChange(parseInt(e.target.value) || 25)}
                    className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
                    {t('recommendations.pomodoro.breakMin', 'Paus (min)')}
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="30"
                    value={breakTime}
                    onChange={(e) => onBreakTimeChange(parseInt(e.target.value) || 5)}
                    className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
                  {t('recommendations.pomodoro.sessionCount', 'Antal Sessioner')}
                </label>
                <input
                  type="number"
                  min="1"
                  max="8"
                  value={totalSessions}
                  onChange={(e) => onTotalSessionsChange(parseInt(e.target.value) || 4)}
                  className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>
            </div>
          )}
        </div>
      )}

      {/* Active Timer Display */}
      {isActive && (
        <div className="text-center mb-6">
          {/* Progress Circle */}
          <div className="relative w-48 h-48 mx-auto mb-6">
            <svg className="w-full h-full transform -rotate-90" viewBox="0 0 100 100">
              {/* Background circle */}
              <circle
                cx="50"
                cy="50"
                r="45"
                stroke="currentColor"
                strokeWidth="8"
                fill="none"
                className="text-gray-200 dark:text-gray-700"
              />
              {/* Progress circle */}
              <circle
                cx="50"
                cy="50"
                r="45"
                stroke="currentColor"
                strokeWidth="8"
                fill="none"
                strokeDasharray={`${2 * Math.PI * 45} `}
                strokeDashoffset={`${2 * Math.PI * 45 * (1 - progress / 100)} `}
                className={`transition-all duration-1000 ${phase === 'work'
                  ? 'text-red-500'
                  : phase === 'break'
                    ? 'text-green-500'
                    : 'text-purple-500'
                  } `}
              />
            </svg>

            {/* Timer Text */}
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <div className="text-4xl font-bold text-gray-900 dark:text-white mb-2">
                {formatPomodoroTime(timeLeft)}
              </div>
              <div className="text-lg font-medium text-gray-600 dark:text-gray-400">
                {phase === 'work' ? t('recommendations.pomodoro.workLabel', 'Arbete') : phase === 'break' ? t('recommendations.pomodoro.breakLabel', 'Paus') : t('recommendations.pomodoro.completedLabel', 'Slutfört')}
              </div>
              <div className="text-sm text-gray-500 dark:text-gray-500">
                {t('recommendations.pomodoro.sessionOf', 'Session {{current}} av {{total}}', { current: session, total: totalSessions })}
              </div>
            </div>
          </div>

          {/* Phase Indicator */}
          <div className="mb-4">
            <div className={`inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium ${phase === 'work'
              ? 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300'
              : phase === 'break'
                ? 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300'
                : 'bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300'
              } `}>
              {phase === 'work' ? '🔴' : phase === 'break' ? '🟢' : '🎉'}
              {phase === 'work'
                ? t('recommendations.pomodoro.focusedWork', 'Fokuserat arbete - {{minutes}} min', { minutes: workTime })
                : phase === 'break'
                  ? t('recommendations.pomodoro.wellEarnedBreak', 'Välförtjänt paus - {{minutes}} min', { minutes: breakTime })
                  : t('recommendations.pomodoro.allSessionsComplete', 'Alla sessioner slutförda!')}
            </div>
          </div>

          {/* Session Progress */}
          <div className="flex justify-center gap-1 mb-4">
            {Array.from({ length: totalSessions }, (_, i) => (
              <div
                key={i}
                className={`w-3 h-3 rounded-full ${i + 1 < session
                  ? 'bg-green-500'
                  : i + 1 === session && phase === 'work'
                    ? 'bg-red-500 animate-pulse'
                    : i + 1 === session && phase === 'break'
                      ? 'bg-green-500 animate-pulse'
                      : 'bg-gray-300 dark:bg-gray-600'
                  } `}
              />
            ))}
          </div>
        </div>
      )}

      {/* Session History */}
      {history.length > 0 && (
        <div className="bg-white dark:bg-gray-800 rounded-lg p-4 mb-6">
          <h4 className="text-sm font-semibold text-gray-900 dark:text-white mb-3">
            {t('recommendations.pomodoro.recentSessions', '📊 Senaste Sessioner')}
          </h4>
          <div className="space-y-2 max-h-32 overflow-y-auto">
            {history.slice(0, 5).map((session, idx) => (
              <div key={`${session.date}-${idx}`} className="flex justify-between text-xs">
                <span className="text-gray-600 dark:text-gray-400">
                  {session.type === 'work' ? '🍅' : '☕'} Session {session.sessionNumber}
                </span>
                <span className="text-gray-500 dark:text-gray-500">
                  {session.workDuration || session.breakDuration}min • {new Date(session.date).toLocaleTimeString(i18n.language)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Control Buttons */}
      <div className="flex justify-center gap-3">
        {!isActive ? (
          <button
            onClick={onStart}
            className="px-6 py-3 bg-red-600 hover:bg-red-700 text-white font-medium rounded-lg transition-colors"
          >
            {t('recommendations.pomodoro.start', '🚀 Starta Pomodoro')}
          </button>
        ) : phase !== 'completed' ? (
          <button
            onClick={onStop}
            className="px-6 py-3 bg-red-600 hover:bg-red-700 text-white font-medium rounded-lg transition-colors"
          >
            {t('recommendations.pomodoro.stop', '⏹️ Stoppa')}
          </button>
        ) : (
          <button
            onClick={onClose}
            className="px-6 py-3 bg-green-600 hover:bg-green-700 text-white font-medium rounded-lg transition-colors"
          >
            {t('recommendations.pomodoro.close', '🎉 Stäng')}
          </button>
        )}
      </div>

      {/* Completion Message */}
      {phase === 'completed' && (
        <div className="text-center mt-6">
          <div className="text-6xl mb-4">🎉</div>
          <h4 className="text-xl font-bold text-green-600 dark:text-green-400 mb-2">
            {t('recommendations.pomodoro.congratsTitle', 'Grattis! Alla Pomodoro-sessioner slutförda!')}
          </h4>
          <p className="text-gray-700 dark:text-gray-300">
            {t('recommendations.pomodoro.congratsBody', 'Du har framgångsrikt genomfört {{count}} fokuserade arbetssessioner. Detta är ett viktigt steg mot bättre produktivitet och fokus!', { count: totalSessions })}
          </p>
        </div>
      )}

    </div>
  );
};
