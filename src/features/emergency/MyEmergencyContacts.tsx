import React, { useContext, useEffect, useId, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { AuthContext } from '../../contexts/AuthContext';
import { getEmergencyContacts, type EmergencyContact } from '../../api/emergencyContacts';
import { logger } from '../../utils/logger';

/**
 * The signed-in person's own emergency contacts on the crisis page, each with
 * a call button. Nothing for a visitor who is not signed in: the page is
 * public and must work for them as it is, so a missing AuthProvider counts
 * as signed out instead of throwing.
 */
const MyEmergencyContacts: React.FC = () => {
  const { t } = useTranslation();
  const user = useContext(AuthContext)?.user ?? null;
  const headingId = useId();
  const [contacts, setContacts] = useState<EmergencyContact[] | null>(null);
  const userId = user?.user_id;

  useEffect(() => {
    if (!userId) return undefined;
    let active = true;
    getEmergencyContacts()
      .then((list) => { if (active) setContacts(list); })
      .catch((error: unknown) => {
        // The crisis lines below still work; this list is extra.
        logger.warn('Could not load emergency contacts', { error });
      });
    return () => { active = false; };
  }, [userId]);

  if (!userId || contacts === null) return null;

  return (
    <section aria-labelledby={headingId} className="mb-8 rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-5">
      <h2 id={headingId} className="text-lg font-bold text-slate-900 dark:text-white mb-3">
        {t('emergencyContacts.mine', 'Dina nödkontakter')}
      </h2>
      {contacts.length === 0 ? (
        <p className="text-sm text-slate-600 dark:text-slate-300">
          {t('emergencyContacts.none', 'Du har inga nödkontakter än.')}{' '}
          <Link to="/profile?tab=account" className="underline font-medium">
            {t('emergencyContacts.addLink', 'Lägg till nödkontakter')}
          </Link>
        </p>
      ) : (
        <ul className="space-y-2">
          {contacts.map((contact) => {
            const label = contact.relation ? `${contact.name} (${contact.relation})` : contact.name;
            return (
              <li key={contact.id ?? contact.phone} className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-slate-800 dark:text-slate-100">
                  <span className="font-medium">{label}</span>{' '}
                  <span className="text-sm text-slate-500 dark:text-slate-400">{contact.phone}</span>
                </span>
                <a
                  href={`tel:${contact.phone}`}
                  className="inline-flex items-center min-h-[44px] px-4 rounded-lg bg-primary-600 text-white text-sm font-semibold"
                >
                  {t('emergencyContacts.call', { defaultValue: 'Ring {{name}}', name: label })}
                </a>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
};

export default MyEmergencyContacts;
