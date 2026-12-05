import { test, expect } from '@playwright/test';
import { mockApiForRealSignIn } from './support/mockApp';

/**
 * What the app keeps between visits is encrypted with this browser's own key.
 *
 * It was encrypted with VITE_ENCRYPTION_KEY, which is in the public bundle.
 * Now a non-extractable key is made in the browser and kept in IndexedDB; the
 * signed-in user is stored encrypted and is restored after a reload.
 */
test.use({ serviceWorkers: 'block' });

test('the signed-in user is stored encrypted and survives a reload', async ({ page }) => {
  await mockApiForRealSignIn(page);
  await page.goto('/login');
  await page.getByTestId('login-email-input').fill('e2e@example.com');
  await page.getByTestId('login-password-input').fill('Ett-langt-losenord-1');
  await page.getByTestId('login-submit-button').click();
  await expect(page).toHaveURL(/\/dashboard/);

  const stored = await page.evaluate(() => localStorage.getItem('secure_user'));
  expect(stored).toBeTruthy();
  expect(stored).not.toContain('e2e@example.com');

  const keyIsStored = await page.evaluate(() => new Promise<boolean>((resolve) => {
    const open = indexedDB.open('lugn-trygg-keys');
    open.onsuccess = () => {
      const get = open.result.transaction('keys', 'readonly').objectStore('keys').get('secure-storage');
      get.onsuccess = () => resolve(get.result instanceof CryptoKey && get.result.extractable === false);
      get.onerror = () => resolve(false);
    };
    open.onerror = () => resolve(false);
  }));
  expect(keyIsStored).toBe(true);

  await page.reload();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
});
