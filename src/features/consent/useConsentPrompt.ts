import { useEffect } from 'react';
import { getUserConsents } from '../../api/consent';
import type { User } from '../../types/index';
import { logger } from '../../utils/logger';
import { needsConsentPrompt } from './consentPrompt';

/**
 * Opens the consent dialog once a signed-in user turns out to have a consent
 * that was never answered. The shared demo account is never asked: it is
 * read-only and seeded with its consents.
 */
export const useConsentPrompt = (user: User | null, open: () => void): void => {
  const userId = user && !user.demo ? user.user_id : null;

  useEffect(() => {
    if (!userId) return undefined;
    let cancelled = false;
    getUserConsents()
      .then((consents) => {
        if (!cancelled && needsConsentPrompt(consents)) open();
      })
      .catch((error: unknown) => {
        // The dialog can wait for the next sign-in; the backend still refuses
        // AI and voice processing without consent.
        logger.warn('Could not read consents', { error });
      });
    return () => {
      cancelled = true;
    };
  }, [userId, open]);
};
