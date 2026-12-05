/**
 * People can keep their own emergency contacts, and call them from the crisis page.
 *
 * Was: the backend could text "emergency contacts" in a crisis, but nothing
 * in the app let anyone add one, so the list was always empty.
 * Now: the profile has an editor for up to three contacts (name, phone,
 * relation, and whether to text them automatically in an acute crisis, off
 * by default), and /crisis lists them with a call button for a signed-in user.
 */
import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { normalizePhone } from '../phone';
import EmergencyContactsEditor from '../EmergencyContactsEditor';
import MyEmergencyContacts from '../MyEmergencyContacts';
import { AuthContext } from '../../../contexts/AuthContext';
import type { AuthContextProps } from '../../../types/index';

const { getMock, saveMock, authState } = vi.hoisted(() => ({
  getMock: vi.fn(),
  saveMock: vi.fn(),
  authState: { user: { user_id: 'u1', email: 'a@example.test' } as null | { user_id: string; email: string } },
}));
vi.mock('../../../api/emergencyContacts', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/emergencyContacts')>()),
  getEmergencyContacts: getMock,
  saveEmergencyContacts: saveMock,
}));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, options?: string | Record<string, unknown>) => {
      if (typeof options === 'string') return options;
      const text = String(options?.defaultValue ?? key);
      return text.replace(/\{\{(\w+)\}\}/g, (_m, name: string) => String(options?.[name] ?? ''));
    },
  }),
}));

const anna = { id: 'c1', name: 'Anna', phone: '+46701234567', relation: 'Syster', notify: false };

describe('normalizePhone', () => {
  it.each([
    ['070-123 45 67', '+46701234567'],
    ['+46 70 123 45 67', '+46701234567'],
    ['0046701234567', '+46701234567'],
    ['+47 912 34 567', '+4791234567'],
  ])('%s → %s', (input, expected) => expect(normalizePhone(input)).toBe(expected));

  it.each(['12', 'ring mig', ''])('rejects %j', (input) => expect(normalizePhone(input)).toBeNull());
});

describe('EmergencyContactsEditor', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getMock.mockResolvedValue([]);
    saveMock.mockImplementation(async (contacts: unknown) => contacts);
  });

  it('adds a contact who is not texted unless that is chosen', async () => {
    render(<EmergencyContactsEditor />);
    await userEvent.click(await screen.findByRole('button', { name: 'Lägg till kontakt' }));
    await userEvent.type(screen.getByLabelText('Namn'), 'Anna');
    await userEvent.type(screen.getByLabelText('Telefonnummer'), '070-123 45 67');
    expect(screen.getByRole('checkbox', { name: /Skicka sms/ })).not.toBeChecked();

    await userEvent.click(screen.getByRole('button', { name: 'Spara nödkontakter' }));

    await waitFor(() => expect(saveMock).toHaveBeenCalledWith([
      expect.objectContaining({ name: 'Anna', phone: '+46701234567', notify: false }),
    ]));
    expect(await screen.findByRole('status')).toHaveTextContent('Nödkontakterna är sparade.');
  });

  it('says which field is wrong and does not save', async () => {
    render(<EmergencyContactsEditor />);
    await userEvent.click(await screen.findByRole('button', { name: 'Lägg till kontakt' }));
    await userEvent.type(screen.getByLabelText('Namn'), 'Anna');
    await userEvent.type(screen.getByLabelText('Telefonnummer'), 'ring mig');
    await userEvent.click(screen.getByRole('button', { name: 'Spara nödkontakter' }));

    expect(await screen.findByText('Ange ett giltigt telefonnummer, till exempel 070-123 45 67.')).toBeInTheDocument();
    expect(saveMock).not.toHaveBeenCalled();
  });

  it('allows three contacts at most and can remove one', async () => {
    getMock.mockResolvedValue([anna, { ...anna, id: 'c2', name: 'Bo' }, { ...anna, id: 'c3', name: 'Cia' }]);
    render(<EmergencyContactsEditor />);
    expect(await screen.findByRole('button', { name: 'Lägg till kontakt' })).toBeDisabled();

    await userEvent.click(screen.getByRole('button', { name: 'Ta bort Bo' }));
    expect(screen.getByRole('button', { name: 'Lägg till kontakt' })).toBeEnabled();
    expect(screen.queryByDisplayValue('Bo')).not.toBeInTheDocument();
  });

  it('turns automatic texting on when chosen', async () => {
    getMock.mockResolvedValue([anna]);
    render(<EmergencyContactsEditor />);
    await userEvent.click(await screen.findByRole('checkbox', { name: /Skicka sms till Anna/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Spara nödkontakter' }));
    await waitFor(() => expect(saveMock).toHaveBeenCalledWith([expect.objectContaining({ notify: true })]));
  });

  it('says so in Swedish when saving fails', async () => {
    getMock.mockResolvedValue([anna]);
    saveMock.mockRejectedValue(new Error('Request failed with status code 500'));
    render(<EmergencyContactsEditor />);
    await userEvent.click(await screen.findByRole('button', { name: 'Spara nödkontakter' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Nödkontakterna kunde inte sparas. Försök igen.');
  });
});

describe('MyEmergencyContacts on the crisis page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    authState.user = { user_id: 'u1', email: 'a@example.test' };
  });

  const renderList = () => render(
    <AuthContext.Provider value={authState as unknown as AuthContextProps}>
      <MemoryRouter><MyEmergencyContacts /></MemoryRouter>
    </AuthContext.Provider>,
  );

  it('lists the contacts with a call button', async () => {
    getMock.mockResolvedValue([anna]);
    renderList();
    const section = await screen.findByRole('region', { name: 'Dina nödkontakter' });
    const call = within(section).getByRole('link', { name: 'Ring Anna (Syster)' });
    expect(call).toHaveAttribute('href', 'tel:+46701234567');
  });

  it('points to the profile when there are none', async () => {
    getMock.mockResolvedValue([]);
    renderList();
    expect(await screen.findByRole('link', { name: 'Lägg till nödkontakter' })).toHaveAttribute('href', '/profile?tab=account');
  });

  it('works outside an AuthProvider, as a signed-out page', () => {
    const { container } = render(<MemoryRouter><MyEmergencyContacts /></MemoryRouter>);
    expect(container).toBeEmptyDOMElement();
    expect(getMock).not.toHaveBeenCalled();
  });

  it('shows nothing and asks nothing for a visitor who is not signed in', () => {
    authState.user = null;
    const { container } = renderList();
    expect(container).toBeEmptyDOMElement();
    expect(getMock).not.toHaveBeenCalled();
  });
});
