/**
 * Tests for secureStorage and tokenStorage.
 *
 * jsdom has no IndexedDB, so this browser has no device key here and
 * secureStorage keeps values in memory (see secureStorage.deviceKey.test.ts
 * for the encrypted path).
 */

vi.mock('../deviceKey', () => ({ loadOrCreateDeviceKey: vi.fn().mockResolvedValue(null) }));

vi.mock('../logger', () => ({
  logger: {
    log: vi.fn(), debug: vi.fn(), info: vi.fn(),
    warn: vi.fn(), error: vi.fn(),
  },
}));

import { secureStorage, tokenStorage } from '../secureStorage';

describe('secureStorage (no device key)', () => {
  beforeEach(() => {
    localStorage.clear();
    secureStorage.clear();
  });

  it('returns null for a missing key', async () => {
    expect(await secureStorage.getItem('nonexistent')).toBeNull();
  });

  it('removeItem forgets the value', async () => {
    await secureStorage.setItem('del-key', 'val');
    secureStorage.removeItem('del-key');
    expect(await secureStorage.getItem('del-key')).toBeNull();
  });

  it('clear removes secure_ items and the in-memory ones, and keeps the rest', async () => {
    localStorage.setItem('other', 'keep');
    localStorage.setItem('secure_left', 'x');
    await secureStorage.setItem('a', '1');

    secureStorage.clear();

    expect(await secureStorage.getItem('a')).toBeNull();
    expect(localStorage.getItem('secure_left')).toBeNull();
    expect(localStorage.getItem('other')).toBe('keep');
  });

  it('isAvailable needs both IndexedDB and Web Crypto', () => {
    vi.stubGlobal('indexedDB', {});
    vi.stubGlobal('crypto', { subtle: {} });
    expect(secureStorage.isAvailable()).toBe(true);
    vi.stubGlobal('indexedDB', undefined);
    expect(secureStorage.isAvailable()).toBe(false);
    vi.unstubAllGlobals();
  });
});

describe('tokenStorage', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('stores and retrieves access token', async () => {
    await tokenStorage.setAccessToken('access-123');
    const token = await tokenStorage.getAccessToken();
    expect(token).toBe('access-123');
  });

  it('does not expose refresh token to JavaScript', async () => {
    await tokenStorage.setRefreshToken('refresh-abc');
    const token = await tokenStorage.getRefreshToken();
    expect(token).toBeNull();
  });

  it('clearTokens removes both tokens', async () => {
    await tokenStorage.setAccessToken('a');
    await tokenStorage.setRefreshToken('b');

    tokenStorage.clearTokens();

    expect(await tokenStorage.getAccessToken()).toBeNull();
    expect(await tokenStorage.getRefreshToken()).toBeNull();
  });

  it('setRefreshToken is a no-op (httpOnly cookie managed)', async () => {
    // Should not throw and should not store anything in JS-accessible storage
    await expect(tokenStorage.setRefreshToken('secret-refresh')).resolves.toBeUndefined();
    expect(await tokenStorage.getRefreshToken()).toBeNull();
  });
});
