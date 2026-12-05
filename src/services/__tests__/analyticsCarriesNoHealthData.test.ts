/**
 * Nothing about how someone feels, or who they are, leaves in an analytics event.
 *
 * Events go to Vercel Web Analytics and into Sentry breadcrumbs. 'Mood Logged'
 * carried the mood value and its label, the peer chat events a user id and a
 * room id, and the crisis event the indicators that were detected. None of it
 * was behind a consent choice, and none of it is needed to count that a
 * feature was used. Sentry was also given the e-mail address.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';

const sentry = vi.hoisted(() => ({
  addBreadcrumb: vi.fn(), setUser: vi.fn(), captureMessage: vi.fn(), setTag: vi.fn(), setContext: vi.fn(),
}));
vi.mock('../sentryClient', () => ({ ...sentry, isSentryConfigured: () => true }));
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));

import { analytics } from '../analytics';

const sent = () => JSON.stringify([
  sentry.addBreadcrumb.mock.calls, sentry.captureMessage.mock.calls, sentry.setUser.mock.calls,
  (window as unknown as { va: ReturnType<typeof vi.fn> }).va.mock.calls,
]);

describe('analytics events', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (window as unknown as { va: unknown }).va = vi.fn();
  });

  it('counts a mood log without saying what the mood was', () => {
    analytics.track('Mood Logged', { mood_value: 2, mood_text: 'Ledsen', has_note: true, subscription_tier: 'free' });

    const out = sent();
    expect(out).toContain('Mood Logged');
    expect(out).toContain('has_note');
    expect(out).toContain('subscription_tier');
    expect(out).not.toContain('Ledsen');
    expect(out).not.toContain('mood_value');
    expect(out).not.toContain('mood_text');
  });

  it('drops who and where from an event', () => {
    analytics.track('Peer Chat Joined', { userId: 'uid-123', user_id: 'uid-123', roomId: 'room-9', email: 'a@b.se', feature: 'peer' });

    const out = sent();
    expect(out).toContain('feature');
    expect(out).not.toContain('uid-123');
    expect(out).not.toContain('room-9');
    expect(out).not.toContain('a@b.se');
  });

  it('reports that crisis indicators were detected, not which', () => {
    analytics.health.crisisDetected(['självmordstankar', 'hopplöshet']);

    const out = sent();
    expect(out).toContain('Crisis Indicators Detected');
    expect(out).not.toContain('självmordstankar');
    expect(out).not.toContain('hopplöshet');
  });

  it('gives Sentry the user id and not the e-mail address', () => {
    analytics.identify('uid-123', { email: 'anna.svensson@example.se' });

    expect(sentry.setUser).toHaveBeenCalledWith({ id: 'uid-123' });
    expect(sent()).not.toContain('anna');
  });
});
