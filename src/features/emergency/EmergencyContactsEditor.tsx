import React, { useEffect, useId, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  getEmergencyContacts,
  saveEmergencyContacts,
  MAX_EMERGENCY_CONTACTS,
  type EmergencyContact,
} from '../../api/emergencyContacts';
import { logger } from '../../utils/logger';
import { normalizePhone } from './phone';

interface Row extends EmergencyContact {
  /** Stable React key for a row that has no id yet. */
  key: string;
}

interface RowErrors {
  name?: string;
  phone?: string;
  relation?: string;
}

const MAX_NAME = 60;
const MAX_RELATION = 40;

let rowCounter = 0;
const toRow = (contact: EmergencyContact): Row => ({ ...contact, key: contact.id ?? `new-${++rowCounter}` });
const emptyRow = (): Row => ({ key: `new-${++rowCounter}`, name: '', phone: '', relation: '', notify: false });

/**
 * The person's own emergency contacts: up to three, each with a phone number
 * and, only if they choose it, an automatic text in an acute crisis.
 */
const EmergencyContactsEditor: React.FC = () => {
  const { t } = useTranslation();
  const idPrefix = useId();
  const [rows, setRows] = useState<Row[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [errors, setErrors] = useState<Record<string, RowErrors>>({});
  const [status, setStatus] = useState<'idle' | 'saving' | 'saved' | 'error' | 'loadError'>('idle');

  useEffect(() => {
    let active = true;
    getEmergencyContacts()
      .then((contacts) => { if (active) setRows(contacts.map(toRow)); })
      .catch((error: unknown) => {
        logger.warn('Could not load emergency contacts', { error });
        if (active) setStatus('loadError');
      })
      .finally(() => { if (active) setLoaded(true); });
    return () => { active = false; };
  }, []);

  const update = (key: string, change: Partial<EmergencyContact>) => {
    setRows((current) => current.map((row) => (row.key === key ? { ...row, ...change } : row)));
    setStatus('idle');
  };

  const validate = (): { contacts: EmergencyContact[]; found: Record<string, RowErrors> } => {
    const found: Record<string, RowErrors> = {};
    const contacts = rows.map((row) => {
      const name = row.name.trim().replace(/\s+/g, ' ');
      const relation = row.relation.trim().replace(/\s+/g, ' ');
      const phone = normalizePhone(row.phone);
      const rowErrors: RowErrors = {};
      if (!name || name.length > MAX_NAME) {
        rowErrors.name = t('emergencyContacts.nameError', 'Skriv ett namn på högst 60 tecken.');
      }
      if (!phone) {
        rowErrors.phone = t('emergencyContacts.phoneError', 'Ange ett giltigt telefonnummer, till exempel 070-123 45 67.');
      }
      if (relation.length > MAX_RELATION) {
        rowErrors.relation = t('emergencyContacts.relationError', 'Högst 40 tecken.');
      }
      if (Object.keys(rowErrors).length) found[row.key] = rowErrors;
      return { ...(row.id ? { id: row.id } : {}), name, phone: phone ?? row.phone, relation, notify: row.notify };
    });
    return { contacts, found };
  };

  const save = async () => {
    const { contacts, found } = validate();
    setErrors(found);
    if (Object.keys(found).length) return;
    setStatus('saving');
    try {
      setRows((await saveEmergencyContacts(contacts)).map(toRow));
      setStatus('saved');
    } catch (error: unknown) {
      logger.warn('Could not save emergency contacts', { error });
      setStatus('error');
    }
  };

  if (!loaded) {
    return <p className="text-sm text-gray-500">{t('emergencyContacts.loading', 'Hämtar nödkontakter…')}</p>;
  }

  return (
    <section aria-labelledby={`${idPrefix}-title`} className="space-y-4">
      <div>
        <h3 id={`${idPrefix}-title`} className="text-lg font-semibold text-gray-900 dark:text-white">
          {t('emergencyContacts.title', 'Nödkontakter')}
        </h3>
        <p className="text-sm text-gray-600 dark:text-gray-400">
          {t('emergencyContacts.intro', 'Personer du vill kunna nå snabbt när det är svårt. De visas med en ringknapp på sidan Hjälp och stöd.')}
        </p>
        <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
          {t('emergencyContacts.notifyIntro', 'Om du slår på sms för en kontakt får den ett meddelande med ditt namn om appen upptäcker en akut kris. Det är avslaget tills du väljer det.')}
        </p>
      </div>

      {status === 'loadError' && (
        <p role="alert" className="text-sm text-red-700 dark:text-red-300">
          {t('emergencyContacts.loadError', 'Nödkontakterna kunde inte hämtas. Försök igen senare.')}
        </p>
      )}

      {rows.map((row) => {
        const rowErrors = errors[row.key] ?? {};
        const id = (field: string) => `${idPrefix}-${row.key}-${field}`;
        const who = row.name.trim() || t('emergencyContacts.thisContact', 'kontakten');
        return (
          <fieldset key={row.key} className="rounded-xl border border-gray-200 dark:border-gray-700 p-4 space-y-3">
            <legend className="sr-only">{who}</legend>
            <div className="grid gap-3 sm:grid-cols-3">
              {([
                ['name', t('emergencyContacts.name', 'Namn'), 'text', 'name'],
                ['phone', t('emergencyContacts.phone', 'Telefonnummer'), 'tel', 'tel'],
                ['relation', t('emergencyContacts.relation', 'Relation (valfritt)'), 'text', 'off'],
              ] as const).map(([field, label, type, autoComplete]) => (
                <div key={field}>
                  <label htmlFor={id(field)} className="block text-sm font-medium text-gray-700 dark:text-gray-300">
                    {label}
                  </label>
                  <input
                    id={id(field)}
                    type={type}
                    autoComplete={autoComplete}
                    value={row[field]}
                    onChange={(event) => update(row.key, { [field]: event.target.value })}
                    aria-invalid={Boolean(rowErrors[field])}
                    aria-describedby={rowErrors[field] ? id(`${field}-error`) : undefined}
                    className="mt-1 w-full min-h-[44px] rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 px-3 text-gray-900 dark:text-white"
                  />
                  {rowErrors[field] && (
                    <p id={id(`${field}-error`)} className="mt-1 text-xs text-red-700 dark:text-red-300">
                      {rowErrors[field]}
                    </p>
                  )}
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300 min-h-[44px]">
                <input
                  type="checkbox"
                  checked={row.notify}
                  onChange={(event) => update(row.key, { notify: event.target.checked })}
                />
                {t('emergencyContacts.notify', { defaultValue: 'Skicka sms till {{name}} om appen upptäcker en akut kris', name: who })}
              </label>
              <button
                type="button"
                onClick={() => { setRows((current) => current.filter((r) => r.key !== row.key)); setStatus('idle'); }}
                className="min-h-[44px] px-3 rounded-lg border border-red-300 text-red-700 dark:border-red-700 dark:text-red-300 text-sm"
              >
                {t('emergencyContacts.remove', { defaultValue: 'Ta bort {{name}}', name: who })}
              </button>
            </div>
          </fieldset>
        );
      })}

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => { setRows((current) => [...current, emptyRow()]); setStatus('idle'); }}
          disabled={rows.length >= MAX_EMERGENCY_CONTACTS}
          className="min-h-[44px] px-4 rounded-lg border border-gray-300 dark:border-gray-600 text-sm font-medium disabled:opacity-50"
        >
          {t('emergencyContacts.add', 'Lägg till kontakt')}
        </button>
        <button
          type="button"
          onClick={save}
          disabled={status === 'saving'}
          className="min-h-[44px] px-4 rounded-lg bg-primary-600 text-white text-sm font-semibold disabled:opacity-50"
        >
          {t('emergencyContacts.save', 'Spara nödkontakter')}
        </button>
      </div>

      {status === 'saved' && (
        <p role="status" className="text-sm text-green-700 dark:text-green-300">
          {t('emergencyContacts.saved', 'Nödkontakterna är sparade.')}
        </p>
      )}
      {status === 'error' && (
        <p role="alert" className="text-sm text-red-700 dark:text-red-300">
          {t('emergencyContacts.saveError', 'Nödkontakterna kunde inte sparas. Försök igen.')}
        </p>
      )}
    </section>
  );
};

export default EmergencyContactsEditor;
