/**
 * A demo session says that it is a demo and that nothing is saved.
 *
 * The demo account is shared and read-only (the server answers DEMO_READ_ONLY
 * to every write), so without a notice a visitor would type a journal entry
 * and see it fail with no reason given.
 */
import React from 'react';
import { render, screen } from '@testing-library/react';
import DemoBanner from '../DemoBanner';

const authState = vi.hoisted(() => ({ user: null as null | { user_id: string; email: string; demo?: boolean } }));
vi.mock('../../../contexts/AuthContext', () => ({ useAuth: () => authState }));

describe('DemoBanner', () => {
  it('tells a demo visitor that nothing is saved', () => {
    authState.user = { user_id: 'demo', email: 'demo@example.test', demo: true };
    render(<DemoBanner />);
    expect(screen.getByRole('status')).toHaveTextContent(
      'Demoläge: du kan utforska appen, men inget du skriver eller ändrar sparas.',
    );
  });

  it('shows nothing for a normal account', () => {
    authState.user = { user_id: 'u1', email: 'a@example.test' };
    const { container } = render(<DemoBanner />);
    expect(container).toBeEmptyDOMElement();
  });
});
