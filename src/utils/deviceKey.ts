/**
 * This browser's own key for secureStorage.
 *
 * An AES-GCM key generated here with Web Crypto as non-extractable: script on
 * the page can use it but never read its bytes, and it is not in the bundle.
 * It is kept in IndexedDB (a CryptoKey can be stored there as is) so stored
 * values survive a reload. Resolves to null when Web Crypto or IndexedDB is
 * missing, or the browser refuses (private mode); secureStorage then keeps
 * values in memory only.
 */
const DB_NAME = 'lugn-trygg-keys';
const STORE = 'keys';
const KEY_ID = 'secure-storage';

const request = <T>(req: IDBRequest<T>): Promise<T> =>
  new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });

const openDb = (): Promise<IDBDatabase> =>
  new Promise((resolve, reject) => {
    const open = indexedDB.open(DB_NAME, 1);
    open.onupgradeneeded = () => {
      open.result.createObjectStore(STORE);
    };
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(open.error);
  });

export async function loadOrCreateDeviceKey(): Promise<CryptoKey | null> {
  if (typeof indexedDB === 'undefined' || !globalThis.crypto?.subtle) {
    return null;
  }
  try {
    const db = await openDb();
    try {
      const stored = await request(db.transaction(STORE, 'readonly').objectStore(STORE).get(KEY_ID));
      if (stored instanceof CryptoKey) {
        return stored;
      }
      const key = await globalThis.crypto.subtle.generateKey(
        { name: 'AES-GCM', length: 256 },
        false,
        ['encrypt', 'decrypt'],
      );
      await request(db.transaction(STORE, 'readwrite').objectStore(STORE).put(key, KEY_ID));
      return key;
    } finally {
      db.close();
    }
  } catch {
    return null;
  }
}
