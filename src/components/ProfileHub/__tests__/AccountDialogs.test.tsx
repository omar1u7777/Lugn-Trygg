/**
 * The e-mail, password and two-factor dialogs, moved out of ProfileHub.tsx.
 *
 * They were written inline in a 1,000-line component and shared one error
 * map and one loading flag. Each dialog now keeps its own form, errors and
 * loading, calls the server itself, and tells the page how it went.
 */
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { vi, describe, it, expect, beforeEach } from 'vitest';

const api = vi.hoisted(() => ({
  changeEmail: vi.fn(),
  changePassword: vi.fn(),
  verify2FASetup: vi.fn(),
}));
vi.mock('../../../api/api', () => api);
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => ({
      'profileHub.newEmail': 'Ny e-postadress',
      'profileHub.currentPassword': 'Nuvarande lösenord',
      'profileHub.newPassword': 'Nytt lösenord',
      'profileHub.confirmNewPassword': 'Bekräfta nytt lösenord',
      'profileHub.changeEmail': 'Ändra e-post',
      'profileHub.changePassword': 'Ändra lösenord',
      'profileHub.verificationCode': 'Verifieringskod',
      'profileHub.enable2FA': 'Aktivera 2FA',
      'common.cancel': 'Avbryt',
    }[key] ?? key),
  }),
}));

// The QR code image loads lazily through IntersectionObserver, which jsdom lacks.
class StubIntersectionObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.IntersectionObserver = StubIntersectionObserver as unknown as typeof IntersectionObserver;

import { ChangeEmailDialog, ChangePasswordDialog, TwoFactorSetupDialog } from '../AccountDialogs';

const type = (label: RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe('ChangeEmailDialog', () => {
  beforeEach(() => vi.clearAllMocks());

  it('checks the address and the password before calling the server', () => {
    render(<ChangeEmailDialog open onClose={vi.fn()} onChanged={vi.fn()} onFailed={vi.fn()} />);
    const submit = () => fireEvent.click(screen.getByRole('button', { name: 'Ändra e-post' }));

    submit();
    expect(screen.getByText('E-postadress krävs')).toBeInTheDocument();
    type(/Ny e-postadress/, 'inte-en-adress');
    submit();
    expect(screen.getByText('Ogiltig e-postadress')).toBeInTheDocument();
    type(/Ny e-postadress/, 'new@example.se');
    submit();
    expect(screen.getByText('Nuvarande lösenord krävs')).toBeInTheDocument();
    expect(api.changeEmail).not.toHaveBeenCalled();
  });

  it('reports the new address after a change', async () => {
    api.changeEmail.mockResolvedValue({});
    const onChanged = vi.fn();
    render(<ChangeEmailDialog open onClose={vi.fn()} onChanged={onChanged} onFailed={vi.fn()} />);

    type(/Ny e-postadress/, 'new@example.se');
    type(/Nuvarande lösenord/, 'hemligt');
    fireEvent.click(screen.getByRole('button', { name: 'Ändra e-post' }));

    await waitFor(() => expect(onChanged).toHaveBeenCalledWith('new@example.se'));
    expect(api.changeEmail).toHaveBeenCalledWith('new@example.se', 'hemligt');
  });

  it('reports a refusal to the page', async () => {
    api.changeEmail.mockRejectedValue(new Error('nope'));
    const onFailed = vi.fn();
    render(<ChangeEmailDialog open onClose={vi.fn()} onChanged={vi.fn()} onFailed={onFailed} />);

    type(/Ny e-postadress/, 'new@example.se');
    type(/Nuvarande lösenord/, 'hemligt');
    fireEvent.click(screen.getByRole('button', { name: 'Ändra e-post' }));

    await waitFor(() => expect(onFailed).toHaveBeenCalledTimes(1));
    expect(typeof onFailed.mock.calls[0][0]).toBe('string');
  });
});

describe('ChangePasswordDialog', () => {
  beforeEach(() => vi.clearAllMocks());

  const fill = (current: string, next: string, confirm: string) => {
    type(/Nuvarande lösenord/, current);
    type(/^Nytt lösenord/, next);
    type(/Bekräfta nytt lösenord/, confirm);
    fireEvent.click(screen.getByRole('button', { name: 'Ändra lösenord' }));
  };

  it('rejects a missing current password, a weak one and a mismatch', () => {
    render(<ChangePasswordDialog open onClose={vi.fn()} onChanged={vi.fn()} onFailed={vi.fn()} />);

    fill('', 'Starkt1!lösen', 'Starkt1!lösen');
    expect(screen.getByText('Nuvarande lösenord krävs')).toBeInTheDocument();
    fill('gammalt', 'Starkt1lösen', 'Starkt1lösen');
    expect(screen.getByText('Lösenord måste innehålla specialtecken')).toBeInTheDocument();
    fill('gammalt', 'Starkt1!lösen', 'Annat1!lösen');
    expect(screen.getByText('Lösenorden matchar inte')).toBeInTheDocument();
    expect(api.changePassword).not.toHaveBeenCalled();
  });

  it('reports a change and empties the form', async () => {
    api.changePassword.mockResolvedValue({});
    const onChanged = vi.fn();
    render(<ChangePasswordDialog open onClose={vi.fn()} onChanged={onChanged} onFailed={vi.fn()} />);

    fill('gammalt', 'Starkt1!lösen', 'Starkt1!lösen');

    await waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));
    expect(api.changePassword).toHaveBeenCalledWith('gammalt', 'Starkt1!lösen');
    expect(screen.getByLabelText(/Nuvarande lösenord/)).toHaveValue('');
  });
});

describe('TwoFactorSetupDialog', () => {
  beforeEach(() => vi.clearAllMocks());

  it('takes digits only, at most six, and verifies a full code', async () => {
    api.verify2FASetup.mockResolvedValue({});
    const onVerified = vi.fn();
    render(<TwoFactorSetupDialog open qrCode="data:image/png;base64,AAAA" onClose={vi.fn()} onVerified={onVerified} onFailed={vi.fn()} />);

    type(/Verifieringskod/, '12a');
    expect(screen.getByLabelText(/Verifieringskod/)).toHaveValue('12');
    fireEvent.click(screen.getByRole('button', { name: 'Aktivera 2FA' }));
    expect(screen.getByText('Ange en giltig 6-siffrig kod')).toBeInTheDocument();

    type(/Verifieringskod/, '1234567');
    fireEvent.click(screen.getByRole('button', { name: 'Aktivera 2FA' }));

    await waitFor(() => expect(api.verify2FASetup).toHaveBeenCalledWith('123456'));
    expect(onVerified).toHaveBeenCalledTimes(1);
  });

  it('cannot be confirmed before the QR code is there', () => {
    render(<TwoFactorSetupDialog open qrCode={undefined} onClose={vi.fn()} onVerified={vi.fn()} onFailed={vi.fn()} />);

    expect(screen.getByRole('button', { name: 'Aktivera 2FA' })).toBeDisabled();
  });
});
