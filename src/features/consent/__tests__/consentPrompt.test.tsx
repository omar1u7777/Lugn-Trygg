/**
 * The app asks for the consents nobody has asked for yet.
 *
 * Was: ConsentModal existed but nothing ever opened it, so data processing,
 * AI analysis and voice processing were never asked for; the backend let a
 * missing consent through because "the frontend prompts", and registration
 * only records the terms and the privacy policy.
 * Now: after sign-in the app reads the consents and opens the dialog when any
 * of them has never been answered. A consent that was granted or withdrawn is
 * an answer; the shared read-only demo account is never asked.
 */
import { renderHook, waitFor } from '@testing-library/react';
import { needsConsentPrompt, PROMPTED_CONSENTS } from '../consentPrompt';
import { useConsentPrompt } from '../useConsentPrompt';
import type { UserConsents } from '../../../api/consent';

const { getUserConsentsMock } = vi.hoisted(() => ({ getUserConsentsMock: vi.fn() }));
vi.mock('../../../api/consent', () => ({ getUserConsents: getUserConsentsMock }));

const record = (status: { granted_at: string | null; withdrawn?: boolean; has_consent?: boolean }) => ({
  required: true, description: '', version: '1.0',
  status: { has_consent: status.has_consent ?? Boolean(status.granted_at), version: '1.0', ...status },
});

const allAnswered = (): UserConsents =>
  Object.fromEntries(PROMPTED_CONSENTS.map((type) => [type, record({ granted_at: '2026-12-01T10:00:00Z' })]));

describe('needsConsentPrompt', () => {
  it('asks for terms, privacy, data, AI and voice processing', () => {
    expect([...PROMPTED_CONSENTS].sort()).toEqual(
      ['ai_processing', 'data_processing', 'privacy_policy', 'terms_of_service', 'voice_processing'],
    );
  });

  it('does not ask when every consent has an answer', () => {
    expect(needsConsentPrompt(allAnswered())).toBe(false);
  });

  it('asks when one consent was never answered', () => {
    expect(needsConsentPrompt({ ...allAnswered(), ai_processing: record({ granted_at: null }) })).toBe(true);
  });

  it('asks when one consent is missing from the answer', () => {
    const consents = allAnswered();
    delete consents.voice_processing;
    expect(needsConsentPrompt(consents)).toBe(true);
  });

  it('treats a withdrawal as an answer', () => {
    const withdrawn = record({ granted_at: '2026-12-01T10:00:00Z', withdrawn: true, has_consent: false });
    expect(needsConsentPrompt({ ...allAnswered(), ai_processing: withdrawn })).toBe(false);
  });
});

describe('useConsentPrompt', () => {
  beforeEach(() => vi.clearAllMocks());

  it('opens the dialog for a user with an unanswered consent', async () => {
    getUserConsentsMock.mockResolvedValue({ ...allAnswered(), data_processing: record({ granted_at: null }) });
    const open = vi.fn();
    renderHook(() => useConsentPrompt({ user_id: 'u1', email: 'a@example.test' }, open));
    await waitFor(() => expect(open).toHaveBeenCalledTimes(1));
  });

  it('leaves a user with every consent answered alone', async () => {
    getUserConsentsMock.mockResolvedValue(allAnswered());
    const open = vi.fn();
    renderHook(() => useConsentPrompt({ user_id: 'u1', email: 'a@example.test' }, open));
    await waitFor(() => expect(getUserConsentsMock).toHaveBeenCalled());
    expect(open).not.toHaveBeenCalled();
  });

  it('never asks the demo account or a signed-out visitor', () => {
    const open = vi.fn();
    renderHook(() => useConsentPrompt({ user_id: 'demo', email: 'd@example.test', demo: true }, open));
    renderHook(() => useConsentPrompt(null, open));
    expect(getUserConsentsMock).not.toHaveBeenCalled();
  });

  it('does not open the dialog when the consents cannot be read', async () => {
    getUserConsentsMock.mockRejectedValue(new Error('offline'));
    const open = vi.fn();
    renderHook(() => useConsentPrompt({ user_id: 'u1', email: 'a@example.test' }, open));
    await waitFor(() => expect(getUserConsentsMock).toHaveBeenCalled());
    expect(open).not.toHaveBeenCalled();
  });
});
