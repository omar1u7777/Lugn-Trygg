/**
 * secureStorage encrypts with a key of this browser's own, not one shipped in the bundle.
 *
 * Was: the key was VITE_ENCRYPTION_KEY, built into the public JavaScript, so
 * anyone could decrypt what was stored; the app refused to start without it,
 * the backend was told to use the same value, and where Web Crypto was
 * missing it fell back to CryptoJS with that same key.
 * Now: each browser generates a non-extractable AES-GCM key and keeps it in
 * IndexedDB (deviceKey.ts). Without one, values live in memory for the tab
 * and are not written to localStorage. Data written under the old key cannot
 * be read and is removed, which means signing in once more.
 */
import { webcrypto } from 'node:crypto';

const { deviceKeyMock } = vi.hoisted(() => ({ deviceKeyMock: vi.fn() }));
vi.mock('../deviceKey', () => ({ loadOrCreateDeviceKey: deviceKeyMock }));
vi.mock('../logger', () => ({ logger: { debug: vi.fn(), info: vi.fn(), warn: vi.fn(), error: vi.fn() } }));

const subtle = webcrypto.subtle as unknown as SubtleCrypto;
const newKey = () => subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);

const loadModule = async () => {
  vi.resetModules();
  return import('../secureStorage');
};

describe('secureStorage with a device key', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal('crypto', webcrypto);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('stores ciphertext and reads the value back', async () => {
    deviceKeyMock.mockResolvedValue(await newKey());
    const { secureStorage } = await loadModule();

    await secureStorage.setItem('user', '{"email":"a@example.test"}');

    const raw = localStorage.getItem('secure_user') ?? '';
    expect(raw).not.toContain('a@example.test');
    expect(await secureStorage.getItem('user')).toBe('{"email":"a@example.test"}');
  });

  it('cannot read what another key wrote, and removes it', async () => {
    deviceKeyMock.mockResolvedValue(await newKey());
    const first = await loadModule();
    await first.secureStorage.setItem('user', 'from the old key');

    deviceKeyMock.mockResolvedValue(await newKey());
    const second = await loadModule();

    expect(await second.secureStorage.getItem('user')).toBeNull();
    expect(localStorage.getItem('secure_user')).toBeNull();
  });

  it('drops values in the old CryptoJS fallback format', async () => {
    deviceKeyMock.mockResolvedValue(await newKey());
    localStorage.setItem('secure_user', JSON.stringify({ __secure_method: 'fallback', value: 'U2FsdGVkX1+abc' }));
    const { secureStorage } = await loadModule();

    expect(await secureStorage.getItem('user')).toBeNull();
    expect(localStorage.getItem('secure_user')).toBeNull();
  });
});

describe('secureStorage without a device key', () => {
  beforeEach(() => {
    localStorage.clear();
    deviceKeyMock.mockResolvedValue(null);
  });

  it('keeps the value in memory and writes nothing to localStorage', async () => {
    const { secureStorage } = await loadModule();

    await secureStorage.setItem('user', 'kept in memory');

    expect(localStorage.getItem('secure_user')).toBeNull();
    expect(await secureStorage.getItem('user')).toBe('kept in memory');
    secureStorage.removeItem('user');
    expect(await secureStorage.getItem('user')).toBeNull();
  });

  it('does not hand back plaintext someone put in localStorage', async () => {
    localStorage.setItem('secure_user', '{"email":"planted@example.test"}');
    const { secureStorage } = await loadModule();
    expect(await secureStorage.getItem('user')).toBeNull();
  });
});

describe('no encryption key in the bundle', () => {
  it('no source file reads VITE_ENCRYPTION_KEY', async () => {
    const { readFileSync, readdirSync, statSync } = await import('node:fs');
    const { join } = await import('node:path');
    const files = (dir: string): string[] => readdirSync(dir).flatMap((name) => {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) return name === '__tests__' ? [] : files(path);
      return /\.(ts|tsx)$/.test(name) ? [path] : [];
    });
    expect(files('src').filter((f) => readFileSync(f, 'utf8').includes('VITE_ENCRYPTION_KEY'))).toEqual([]);
  });
});
