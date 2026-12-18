/**
 * The crisis page and the crisis contact data — the three findings a QA pass
 * classed as critical, because each of them fails a person in crisis.
 *
 * BUG-01  The same helpline appeared with three different numbers. Mind
 *         Självmordslinjen is 90101; /recommendations showed 0900-011 200 in
 *         four places, one of them a tel: link that dialled it.
 * BUG-45  This page had no useTranslation at all — 298 lines of hardcoded
 *         Swedish. A user who had switched the app to English or Norwegian
 *         reached the one page where clarity matters most and could not read it.
 * BUG-34  112 appeared only inside the body text of the "Jourhavande Präst"
 *         card, below the fold.
 * BUG-35  The Mind card showed a chat link and no number at all.
 */

import { describe, it, expect, beforeEach, afterAll, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { I18nextProvider } from 'react-i18next';

import i18n from '../../i18n';
import CrisisPage from '../CrisisPage';
import { AuthContext } from '../../contexts/AuthContext';
import type { AuthContextProps } from '../../types/index';
import { CRISIS_LINKS, CRISIS_NUMBERS, CRISIS_RESOURCES, CRISIS_TEL } from '../../config/crisisResources';
import CrisisAlert from '../../components/CrisisAlert';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';

vi.mock('../../utils/logger', () => ({ logger: { error: vi.fn(), debug: vi.fn(), warn: vi.fn() } }));
const { getContactsMock } = vi.hoisted(() => ({ getContactsMock: vi.fn() }));
vi.mock('../../api/emergencyContacts', () => ({ getEmergencyContacts: getContactsMock }));

const renderPage = () =>
  render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter>
        <CrisisPage />
      </MemoryRouter>
    </I18nextProvider>
  );

beforeEach(async () => {
  await i18n.changeLanguage('sv');
});

afterAll(async () => {
  await i18n.changeLanguage('sv');
});

describe('crisis contact data has one source', () => {
  it('states the suicide line as 90101', () => {
    // The number that was wrong in four places. If this ever changes, it
    // changes here and nowhere else.
    expect(CRISIS_NUMBERS.suicideLine).toBe('90101');
    expect(CRISIS_TEL.suicideLine).toBe('tel:90101');
  });

  it('never dials 0900-011 200', () => {
    // That number does not belong to Självmordslinjen. It was on a tel: link,
    // so a tap actually called it.
    const dialled = Object.values(CRISIS_TEL).join(' ');
    expect(dialled).not.toContain('0900');
  });

  it('gives Mind one card with both its phone number and its chat', () => {
    // BUG-35: on this page Mind used to appear as chat and nothing else. Then
    // it appeared twice, as a phone card and a chat card under two names
    // (UI audit Dup-14). One card, both ways in.
    const mindCards = CRISIS_RESOURCES.filter(
      (r) => r.phone === CRISIS_NUMBERS.suicideLine || r.chat?.includes('mind.se'),
    );
    expect(mindCards).toHaveLength(1);
    expect(mindCards[0].phone).toBe(CRISIS_NUMBERS.suicideLine);
    expect(mindCards[0].chat).toBe('https://mind.se/chatt/');
  });
});

describe('the 112 banner is above the fold', () => {
  it('renders before the page heading', () => {
    renderPage();
    const banner = screen.getByRole('alert');
    const heading = screen.getByRole('heading', { level: 1 });

    // Node.compareDocumentPosition: 4 = "heading follows banner".
    expect(banner.compareDocumentPosition(heading) & Node.DOCUMENT_POSITION_FOLLOWING)
      .toBeTruthy();
  });

  it('offers 112 as a link you can tap', () => {
    renderPage();
    const banner = screen.getByRole('alert');
    const call = within(banner).getByRole('link');
    expect(call).toHaveAttribute('href', CRISIS_TEL.emergency);
  });
});

describe('the page follows the chosen language', () => {
  it('renders Swedish when the app is Swedish', async () => {
    renderPage();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Hjälp och Stöd');
  });

  it.each([
    ['en', 'Help and Support'],
    ['no', 'Hjelp og støtte'],
  ])('renders %s when the app is set to it', async (lang, expected) => {
    await i18n.changeLanguage(lang);
    renderPage();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(expected);
  });

  it('translates the resource cards, not just the chrome', async () => {
    // The QA finding was that EVERY string was Swedish, cards included — so a
    // heading-only assertion would not have caught it.
    await i18n.changeLanguage('en');
    renderPage();
    expect(screen.getByText('You are not alone')).toBeInTheDocument();
    expect(screen.getByText(/Support for children and young people/)).toBeInTheDocument();
  });

  it('keeps the phone numbers identical across languages', async () => {
    // Numbers are data, not copy. A locale that disagrees about who to call is
    // the failure this whole file exists to prevent.
    const numbersIn = async (lang: string) => {
      await i18n.changeLanguage(lang);
      const { container, unmount } = render(
        <I18nextProvider i18n={i18n}>
          <MemoryRouter>
            <CrisisPage />
          </MemoryRouter>
        </I18nextProvider>
      );
      const hrefs = Array.from(container.querySelectorAll('a[href^="tel:"]'))
        .map((a) => a.getAttribute('href'))
        .sort();
      unmount();
      return hrefs;
    };

    const sv = await numbersIn('sv');
    const en = await numbersIn('en');
    const no = await numbersIn('no');

    expect(sv.length).toBeGreaterThan(0);
    expect(en).toEqual(sv);
    expect(no).toEqual(sv);
  });
});

describe('CrisisPage numbers', () => {
  it('fills in every number and makes each one callable', async () => {
    const { container } = renderPage();

    expect(container.textContent).not.toContain('{{');
    expect(container.textContent).toMatch(/Ring 112 vid omedelbart livshotande situation/);
    const targets = [...container.querySelectorAll('a[href^="tel:"]')].map((a) => a.getAttribute('href'));
    for (const tel of ['tel:112', 'tel:90101', 'tel:1177']) expect(targets).toContain(tel);
  });
});


// The page had no place for the person's own contacts; a signed-in user now
// sees theirs with a call button, after the national lines.
describe('your own emergency contacts', () => {
  it('are listed for a signed-in user, after the crisis lines', async () => {
    getContactsMock.mockResolvedValue([{ id: 'c1', name: 'Anna', phone: '+46701234567', relation: '', notify: false }]);
    const { container } = render(
      <I18nextProvider i18n={i18n}>
        <AuthContext.Provider value={{ user: { user_id: 'u1', email: 'a@example.test' } } as unknown as AuthContextProps}>
          <MemoryRouter>
            <CrisisPage />
          </MemoryRouter>
        </AuthContext.Provider>
      </I18nextProvider>,
    );

    const section = await screen.findByRole('region', { name: 'Dina nödkontakter' });
    expect(within(section).getByText('Ring Anna')).toHaveAttribute('href', 'tel:+46701234567');
    // Role queries over the whole page are slow; the order only needs hrefs.
    const links = [...container.querySelectorAll('a[href^="tel:"]')].map((link) => link.getAttribute('href'));
    const emergency = links.indexOf(CRISIS_TEL.emergency);
    expect(emergency).toBeGreaterThanOrEqual(0);
    expect(emergency).toBeLessThan(links.indexOf('tel:+46701234567'));
  });

  it('are not asked for when nobody is signed in', () => {
    getContactsMock.mockClear();
    renderPage();
    expect(getContactsMock).not.toHaveBeenCalled();
  });
});

/**
 * Jourhavande medmänniska is 08-702 16 80 (1177, Mind).
 *
 * Was: crisisResources.ts gave a number that is not Jourhavande
 * medmänniska's, and CrisisAlert, the dialog shown on a crisis signal, wrote
 * the same wrong number by hand, along with every other number it showed; its Mind button
 * went to mind.se's front page, not the chat.
 * Now: the number and its tel: link are correct in the one config, and
 * CrisisAlert takes every number and link from it.
 */
describe('Jourhavande medmänniska', () => {
  it('is 08-702 16 80 and dials that number', () => {
    expect(CRISIS_NUMBERS.companion).toBe('08-702 16 80');
    expect(CRISIS_TEL.companion).toBe('tel:08-7021680');
  });

  it('is offered on the crisis page with that number', () => {
    const { container } = renderPage();

    const links = container.querySelectorAll(`a[href="${CRISIS_TEL.companion}"]`);
    expect(links.length).toBeGreaterThan(0);
    expect(container.textContent).toContain('08-702 16 80');
  });
});

describe('the crisis alert dialog', () => {
  const renderAlert = () =>
    render(
      <I18nextProvider i18n={i18n}>
        <CrisisAlert isOpen onClose={() => {}} moodScore={2} />
      </I18nextProvider>
    );

  it('dials only numbers from the crisis config, Jourhavande medmänniska included', () => {
    const { container } = renderAlert();

    const dialled = Array.from(container.querySelectorAll('a[href^="tel:"]')).map((a) => a.getAttribute('href'));
    const known = Object.values(CRISIS_TEL) as string[];
    expect(dialled.length).toBeGreaterThan(0);
    expect(dialled.filter((href) => !known.includes(href ?? ''))).toEqual([]);
    expect(dialled).toContain(CRISIS_TEL.companion);
    expect(container.textContent).toContain(CRISIS_NUMBERS.companion);
  });

  it("takes Mind's chat link from the config", () => {
    const { container } = renderAlert();

    expect(container.querySelector(`a[href="${CRISIS_LINKS.mindChat}"]`)).not.toBeNull();
  });
});

describe('the old Jourhavande medmänniska number', () => {
  it('appears nowhere in the app', () => {
    const root = resolve(__dirname, '../..');
    const files: string[] = [];
    const walk = (dir: string) => {
      for (const name of readdirSync(dir)) {
        const path = join(dir, name);
        if (statSync(path).isDirectory()) walk(path);
        else if (/\.(tsx?|json)$/.test(name)) files.push(path);
      }
    };
    walk(root);

    const old = /702[\s-]?00[\s-]?20/;
    expect(files.filter((file) => old.test(readFileSync(file, 'utf8')))).toEqual([]);
  });
});

