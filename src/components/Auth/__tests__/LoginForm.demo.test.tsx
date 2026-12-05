/**
 * "Testa demo (1-klick)" signs in to the shared demo account.
 *
 * Was: there was no way to look at the app without registering.
 * Now: when VITE_DEMO_LOGIN_ENABLED is set the login page has a demo button.
 * It asks the server for a demo session (the credentials never reach the
 * browser), signs in with it and marks the user as a demo user. When the
 * server has no demo, the page says so in Swedish.
 */
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import LoginForm from '../LoginForm';

const apiMocks = vi.hoisted(() => ({ loginUser: vi.fn(), loginDemo: vi.fn(), api: { post: vi.fn() } }));
const authMock = vi.hoisted(() => ({ login: vi.fn() }));
const envMock = vi.hoisted(() => ({ enabled: true }));

vi.mock('../../../api/index', () => apiMocks);
vi.mock('../../../contexts/AuthContext', () => ({ useAuth: () => authMock }));
vi.mock('../../../hooks/useAccessibility', () => ({ useAccessibility: () => ({ announceToScreenReader: vi.fn() }) }));
vi.mock('../../../services/lazyFirebase', () => ({ loadFirebaseAuthBundle: vi.fn() }));
vi.mock('../../../config/env', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../config/env')>()),
  isDemoLoginEnabled: () => envMock.enabled,
}));
vi.mock('react-router-dom', () => ({
  Link: ({ children, ...props }: { children: React.ReactNode }) => <a {...props}>{children}</a>,
}));

const DEMO_BUTTON = { name: 'Testa demo (1-klick)' };

describe('LoginForm demo button', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    envMock.enabled = true;
  });

  it('is not shown when demo login is off', () => {
    envMock.enabled = false;
    render(<LoginForm />);
    expect(screen.queryByRole('button', DEMO_BUTTON)).not.toBeInTheDocument();
  });

  it('signs in to the demo account and marks the user as demo', async () => {
    apiMocks.loginDemo.mockResolvedValue({
      accessToken: 'demo-token', userId: 'demo-uid',
      user: { email: 'demo@example.test', name: 'Demoanvändare', demo: true },
    });
    render(<LoginForm />);

    await userEvent.click(screen.getByRole('button', DEMO_BUTTON));

    await waitFor(() => expect(authMock.login).toHaveBeenCalledWith('demo-token', expect.objectContaining({
      user_id: 'demo-uid', name: 'Demoanvändare', demo: true,
    })));
    expect(apiMocks.loginUser).not.toHaveBeenCalled();
  });

  it('says in Swedish when the demo is not available', async () => {
    apiMocks.loginDemo.mockRejectedValue({ response: { status: 404, data: { error: 'DEMO_DISABLED', message: 'Demo login is not enabled' } } });
    render(<LoginForm />);

    await userEvent.click(screen.getByRole('button', DEMO_BUTTON));

    expect(await screen.findByText('Demon är inte tillgänglig just nu. Försök igen senare.')).toBeInTheDocument();
    expect(screen.queryByText(/not enabled/)).not.toBeInTheDocument();
    expect(authMock.login).not.toHaveBeenCalled();
  });
});
