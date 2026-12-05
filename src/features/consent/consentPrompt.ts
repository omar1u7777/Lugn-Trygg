import type { BackendConsentType, UserConsents } from '../../api/consent';

/** The consents the consent dialog asks for, as the backend names them. */
export const PROMPTED_CONSENTS: readonly BackendConsentType[] = [
  'terms_of_service',
  'privacy_policy',
  'data_processing',
  'ai_processing',
  'voice_processing',
];

/**
 * True when one of the prompted consents was never answered: no record, or a
 * record that was neither granted nor withdrawn. A withdrawal is an answer and
 * is not asked for again.
 */
export const needsConsentPrompt = (consents: UserConsents): boolean =>
  PROMPTED_CONSENTS.some((type) => {
    const status = consents[type]?.status;
    if (!status) return true;
    return !status.granted_at && !status.withdrawn;
  });
