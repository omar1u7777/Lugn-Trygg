/**
 * Signing in opens the consent dialog when a consent was never answered.
 *
 * Was: AuthContext rendered ConsentModal but nothing set it open, so the
 * dialog never appeared. Its cancel button navigated to "/" and left it open.
 * Now: after sign-in the consents are read and the dialog opens when one is
 * unanswered; cancelling it signs the user out.
 */
import React from 'react';
import { act, render, screen, waitFor, fireEvent } from '@testing-library/react';
import type { User } from '../../types';

const { logoutUserMock, getUserConsentsMock } = vi.hoisted(() => ({
  logoutUserMock: vi.fn().mockResolvedValue(undefined),
  getUserConsentsMock: vi.fn(),
}));

vi.mock('react-router-dom', () => ({
  useNavigate: () => vi.fn(),
  useLocation: () => ({ pathname: '/dashboard', state: null }),
}));
vi.mock('../../api/auth', () => ({ logoutUser: logoutUserMock, refreshAccessToken: vi.fn() }));
vi.mock('../../api/consent', () => ({ getUserConsents: getUserConsentsMock }));
vi.mock('../../utils/secureStorage', () => ({
  tokenStorage: { setAccessToken: vi.fn(), clearTokens: vi.fn() },
  secureStorage: { getItem: vi.fn().mockResolvedValue(null), setItem: vi.fn(), removeItem: vi.fn() },
  purgeUserScopedStorage: vi.fn(),
}));
vi.mock('../../components/Auth/ConsentModal', () => ({
  default: ({ isOpen, onCancel }: { isOpen: boolean; onCancel: () => void }) =>
    isOpen ? <div role="dialog">samtycke<button onClick={onCancel}>Avbryt</button></div> : null,
}));
vi.mock('../../hooks/useDashboardData', () => ({ clearDashboardCache: vi.fn() }));
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));

import { AuthProvider, useAuth } from '../AuthContext';

const user: User = { user_id: 'u1', email: 'a@example.test' };

const SignIn = () => {
  const { login } = useAuth();
  return <button onClick={() => void login('token', user)}>logga in</button>;
};

const unanswered = {
  terms_of_service: { status: { has_consent: true, granted_at: '2026-12-01T00:00:00Z' } },
  privacy_policy: { status: { has_consent: true, granted_at: '2026-12-01T00:00:00Z' } },
  data_processing: { status: { has_consent: false, granted_at: null } },
  ai_processing: { status: { has_consent: false, granted_at: null } },
  voice_processing: { status: { has_consent: false, granted_at: null } },
};

describe('consent prompt after sign-in', () => {
  it('opens the dialog for an unanswered consent and signs out on cancel', async () => {
    getUserConsentsMock.mockResolvedValue(unanswered);
    render(<AuthProvider><SignIn /></AuthProvider>);

    await act(async () => { fireEvent.click(screen.getByText('logga in')); });

    expect(await screen.findByRole('dialog')).toHaveTextContent('samtycke');
    fireEvent.click(screen.getByText('Avbryt'));
    await waitFor(() => expect(logoutUserMock).toHaveBeenCalled());
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});
