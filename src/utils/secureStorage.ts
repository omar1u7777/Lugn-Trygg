/**
 * Secure storage for what the app keeps between visits (the signed-in user).
 *
 * Values are encrypted with AES-GCM under this browser's own key
 * (deviceKey.ts): generated here, non-extractable, kept in IndexedDB, never
 * in the bundle. Where there is no such key (no Web Crypto or IndexedDB,
 * private mode) values are kept in memory for the tab and nothing is written
 * to localStorage.
 *
 * It used to encrypt with a key from the environment that was built into the public
 * JavaScript and so protected nothing. Values written under that key cannot be
 * decrypted now; they are removed and the user signs in once more.
 */

import { logger } from './logger';
import { base64ToBytes, bytesToBase64 } from './base64';
import { loadOrCreateDeviceKey } from './deviceKey';

const PREFIX = 'secure_';
const IV_BYTES = 12;

let keyPromise: Promise<CryptoKey | null> | null = null;
const deviceKey = (): Promise<CryptoKey | null> => {
  keyPromise ??= loadOrCreateDeviceKey().catch(() => null);
  return keyPromise;
};

/** Values for a tab with no device key; gone when the tab closes. */
const memory = new Map<string, string>();

async function encrypt(key: CryptoKey, data: string): Promise<string> {
  const iv = globalThis.crypto.getRandomValues(new Uint8Array(IV_BYTES));
  const sealed = await globalThis.crypto.subtle.encrypt(
    { name: 'AES-GCM', iv }, key, new TextEncoder().encode(data),
  );
  const combined = new Uint8Array(IV_BYTES + sealed.byteLength);
  combined.set(iv, 0);
  combined.set(new Uint8Array(sealed), IV_BYTES);
  return bytesToBase64(combined);
}

async function decrypt(key: CryptoKey, payload: string): Promise<string> {
  const combined = base64ToBytes(payload);
  const opened = await globalThis.crypto.subtle.decrypt(
    { name: 'AES-GCM', iv: combined.slice(0, IV_BYTES) }, key, combined.slice(IV_BYTES),
  );
  return new TextDecoder().decode(opened);
}

export const secureStorage = {
  /** Encrypt and store a value (in memory when there is no device key). */
  async setItem(key: string, value: string): Promise<void> {
    const cryptoKey = await deviceKey();
    if (!cryptoKey) {
      memory.set(key, value);
      return;
    }
    try {
      localStorage.setItem(`${PREFIX}${key}`, await encrypt(cryptoKey, value));
    } catch (error) {
      logger.error(`❌ Failed to store ${key}:`, error);
      throw error;
    }
  },

  /**
   * The stored value, or null. Anything this browser's key cannot decrypt
   * (written under the old bundled key, or planted) is removed.
   */
  async getItem(key: string): Promise<string | null> {
    const cryptoKey = await deviceKey();
    if (!cryptoKey) {
      return memory.get(key) ?? null;
    }
    const stored = localStorage.getItem(`${PREFIX}${key}`);
    if (!stored) {
      return null;
    }
    try {
      return await decrypt(cryptoKey, stored);
    } catch {
      logger.warn(`Stored ${key} could not be decrypted with this browser's key; removing it`);
      localStorage.removeItem(`${PREFIX}${key}`);
      return null;
    }
  },

  removeItem(key: string): void {
    memory.delete(key);
    localStorage.removeItem(`${PREFIX}${key}`);
  },

  /** Remove every secure_ item, and the in-memory ones. */
  clear(): void {
    memory.clear();
    Object.keys(localStorage)
      .filter(key => key.startsWith(PREFIX))
      .forEach(key => localStorage.removeItem(key));
  },

  /** Whether this browser has what a device key needs. */
  isAvailable(): boolean {
    return typeof indexedDB !== 'undefined' && typeof globalThis.crypto?.subtle !== 'undefined';
  },
};

/**
 * Registry of localStorage key prefixes that hold USER-SCOPED data written by
 * feature modules (chat analytics, gratitude challenges, AI personality, …).
 * In a mental-health app this data is sensitive: it MUST be purged on logout
 * so nothing about the previous user survives on a shared device.
 *
 * Any feature that persists per-user data in localStorage must register its
 * prefix here — this list is the single source of truth for logout cleanup.
 */
const USER_SCOPED_KEY_PREFIXES = [
  'chat-analytics-',
  'translation-cache-',
  'preferred-language-',
  'ai-personality-',
  'gratitude_challenge_',
  'user_progress_',
  'article_progress_',
  'lugn_trygg_favorite_stories_',
  'lugn_trygg_daily_usage_',
  'lugn_trygg_subscription_cache_',
  'lugn-trygg-chat-cache',
  'insights_last_generate',
  // Offline queue written by services/offlineStorage.ts. This is the single
  // most sensitive thing the app keeps in localStorage: mood `notes`, memory
  // `content`, and the full bodies of queued POST/PUT requests, all in
  // plaintext. It was absent from this list and offlineStorage's own
  // clearOfflineData() has no callers, so an offline mood entry written by
  // one user stayed readable to the next user of a shared device.
  'lugn_trygg_offline_data',
  // Privacy settings cached by utils/encryptionService.ts under a single
  // unscoped key. Left behind, it became the next user's fallback whenever
  // their backend fetch failed — silently applying user A's analytics
  // opt-out and retention window to user B.
  'privacy_settings',
];

/**
 * Purge all user-scoped feature data from localStorage.
 * Called from every logout path (explicit logout, forced logout on refresh
 * failure, account deletion) to guarantee state synchronization.
 */
export function purgeUserScopedStorage(): void {
  try {
    Object.keys(localStorage)
      .filter(key => USER_SCOPED_KEY_PREFIXES.some(prefix => key.startsWith(prefix)))
      .forEach(key => localStorage.removeItem(key));
  } catch (error) {
    logger.warn('Failed to purge user-scoped storage on logout', { error });
  }
}

/**
 * Token Storage - High-level API for auth tokens
 */
export const tokenStorage = {
  _accessToken: null as string | null,

  /**
   * Store access token in-memory only (never persisted)
   */
  async setAccessToken(token: string): Promise<void> {
    this._accessToken = token;
  },

  /**
   * Get in-memory access token
   */
  async getAccessToken(): Promise<string | null> {
    return this._accessToken;
  },

  /**
   * Refresh token is now httpOnly cookie-only and never stored in JS-accessible storage.
   */
  async setRefreshToken(_token: string): Promise<void> {
    logger.debug('Ignored setRefreshToken call: refresh tokens are cookie-managed.');
  },

  /**
   * Refresh token cannot be read from JS when stored in httpOnly cookies.
   */
  async getRefreshToken(): Promise<string | null> {
    return null;
  },

  /**
   * Clear all tokens
   */
  clearTokens(): void {
    this._accessToken = null;
  }
};

// Clean up legacy persisted tokens from previous versions.
if (typeof window !== 'undefined') {
  try {
    localStorage.removeItem('secure_token');
    localStorage.removeItem('secure_refresh_token');
  } catch {
    // localStorage may be unavailable in some test environments
  }
}
