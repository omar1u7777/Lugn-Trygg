/**
 * The login page links to the privacy policy and the terms.
 *
 * Was: the login page had no link to either document, so a returning user
 * could not reach them from there without signing in first.
 * Now: below the form there are two quiet links, "Integritetspolicy" to
 * /privacy and "Användarvillkor" to /terms, the public routes LegalPages
 * serves. The real router is used so that the test checks the href a
 * browser would follow.
 */
import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import LoginForm from '../LoginForm';

vi.mock('../../../api/index', () => ({ loginUser: vi.fn(), loginDemo: vi.fn(), api: { post: vi.fn() } }));
vi.mock('../../../contexts/AuthContext', () => ({ useAuth: () => ({ login: vi.fn() }) }));
vi.mock('../../../hooks/useAccessibility', () => ({ useAccessibility: () => ({ announceToScreenReader: vi.fn() }) }));
vi.mock('../../../services/lazyFirebase', () => ({ loadFirebaseAuthBundle: vi.fn() }));

const renderLogin = () => render(<MemoryRouter><LoginForm /></MemoryRouter>);

describe('LoginForm legal links', () => {
  it('links to the privacy policy at /privacy', () => {
    renderLogin();
    expect(screen.getByRole('link', { name: 'Integritetspolicy' })).toHaveAttribute('href', '/privacy');
  });

  it('links to the terms at /terms', () => {
    renderLogin();
    expect(screen.getByRole('link', { name: 'Användarvillkor' })).toHaveAttribute('href', '/terms');
  });
});
