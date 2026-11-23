/**
 * The crisis page opens without a connection.
 *
 * With no network the app replaced every page with an "offline" screen before
 * routing ran, the public crisis page included: phone numbers that need no
 * server were unreachable at the moment someone might need them most.
 */
import { describe, it, expect } from 'vitest';
import { isAvailableOffline } from '../offlineRoutes';

describe('isAvailableOffline', () => {
  it.each(['/crisis', '/crisis/', '/privacy', '/terms'])('%s is shown offline', (path) => {
    expect(isAvailableOffline(path)).toBe(true);
  });

  it.each(['/', '/dashboard', '/mood-basic', '/crisis-plan', '/ai-chat'])('%s needs a connection', (path) => {
    expect(isAvailableOffline(path)).toBe(false);
  });
});
