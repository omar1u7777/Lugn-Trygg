import React from 'react';
import { useTranslation } from 'react-i18next';
import { StarIcon, CreditCardIcon, GiftIcon } from '@heroicons/react/24/outline';
import { Card, Button } from '../ui/tailwind';

export interface PlanCardProps {
  isPremium: boolean;
  isTrial: boolean;
  /** Per day; historyDays -1 is unlimited. */
  limits: { moodLogsPerDay: number; chatMessagesPerDay: number; historyDays: number };
  /** Today's use. */
  usage: { moodLogs: number; chatMessages: number };
  remainingMoodLogs: number;
  remainingMessages: number;
  onUpgrade: () => void;
}

/** The person's plan and, on the free plan, today's use and the upgrade. */
export const PlanCard: React.FC<PlanCardProps> = ({
  isPremium, isTrial, limits, usage, remainingMoodLogs, remainingMessages, onUpgrade,
}) => {
  const { t } = useTranslation();
  return (
    <Card padding="none" className={`mb-6 sm:mb-8 overflow-hidden ${isPremium ? 'bg-linear-to-r from-accent-400 to-accent-500' : isTrial ? 'bg-linear-to-r from-primary-500 to-primary-600' : 'bg-linear-to-r from-primary-50 to-primary-100 dark:from-primary-800 dark:to-primary-700'}`}>
      <div className="p-4 sm:p-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className={`w-14 h-14 rounded-full flex items-center justify-center ${isPremium ? 'bg-white/20' : isTrial ? 'bg-white/20' : 'bg-primary-200 dark:bg-primary-900/40'}`}>
              {isPremium ? (
                <StarIcon className="w-8 h-8 text-white" />
              ) : isTrial ? (
                <GiftIcon className="w-8 h-8 text-white" />
              ) : (
                <CreditCardIcon className="w-8 h-8 text-primary-600 dark:text-primary-300" />
              )}
            </div>
            <div>
              <h3 className={`text-xl sm:text-2xl font-bold ${isPremium ? 'text-white' : isTrial ? 'text-white' : 'text-primary-800 dark:text-primary-100'}`}>
                {isPremium ? `⭐ ${t('profileHub.premiumMember')}` : isTrial ? `🎁 ${t('profileHub.trial')}` : `🆓 ${t('profileHub.freePlan')}`}
              </h3>
              <p className={`text-sm ${isPremium ? 'text-white/80' : isTrial ? 'text-white/80' : 'text-primary-700 dark:text-primary-200'}`}>
                {isPremium
                  ? t('profileHub.unlimitedAccess')
                  : isTrial
                    ? t('profileHub.unlimitedAccess')
                    : `${remainingMoodLogs} humörloggningar kvar idag • ${remainingMessages} chattmeddelanden kvar`
                }
              </p>
            </div>
          </div>

          {!isPremium && !isTrial && (
            <Button
              variant="primary"
              className="bg-linear-to-r from-amber-500 to-amber-600 hover:from-amber-600 hover:to-amber-700 text-white font-bold"
              onClick={onUpgrade}
            >
              {t('profileHub.upgradeToPremium')}
            </Button>
          )}
        </div>

        {/* Usage bars for free users (not trial/premium) */}
        {!isPremium && !isTrial && (
          <div className="mt-4 pt-4 border-t border-primary-200 dark:border-primary-700/50">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-primary-700 dark:text-primary-200">{t('profileHub.moodLogs')}</span>
                  <span className="font-medium text-primary-800 dark:text-primary-100">{usage.moodLogs}/{limits.moodLogsPerDay}</span>
                </div>
                <div className="w-full bg-primary-200/60 dark:bg-primary-900/40 rounded-full h-2">
                  <div
                    className="bg-primary-500 h-2 rounded-full transition-all"
                    style={{ width: `${Math.min((usage.moodLogs / limits.moodLogsPerDay) * 100, 100)}%` }}
                  />
                </div>
              </div>
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-primary-700 dark:text-primary-200">{t('profileHub.chatMessages')}</span>
                  <span className="font-medium text-primary-800 dark:text-primary-100">{usage.chatMessages}/{limits.chatMessagesPerDay}</span>
                </div>
                <div className="w-full bg-primary-200/60 dark:bg-primary-900/40 rounded-full h-2">
                  <div
                    className="bg-secondary-500 h-2 rounded-full transition-all"
                    style={{ width: `${Math.min((usage.chatMessages / limits.chatMessagesPerDay) * 100, 100)}%` }}
                  />
                </div>
              </div>
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-primary-700 dark:text-primary-200">{t('profileHub.history')}</span>
                  <span className="font-medium text-primary-800 dark:text-primary-100">{limits.historyDays === -1 ? '∞' : `${limits.historyDays} dagar`}</span>
                </div>
                <div className="w-full bg-primary-200/60 dark:bg-primary-900/40 rounded-full h-2">
                  <div className="bg-amber-500 h-2 rounded-full transition-all" style={{ width: '100%' }} />
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
};
