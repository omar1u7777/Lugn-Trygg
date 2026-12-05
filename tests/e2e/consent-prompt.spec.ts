import { test, expect } from '@playwright/test';
import { signInWithMockApi } from './support/mockApp';

/**
 * The consent dialog opens for someone who has not answered it, and only then.
 *
 * It never opened: nothing set it open, so data, AI and voice processing were
 * never asked for. It also had no voice option and two of its boxes had no text.
 */
test.use({ serviceWorkers: 'block' });

test('asks a user with unanswered consents, including voice, and saves the answer', async ({ page }) => {
  await signInWithMockApi(page, { consentsAnswered: false });
  const saved = page.waitForRequest((r) => r.url().endsWith('/api/v1/consent') && r.method() === 'POST');
  await page.goto('/dashboard');

  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', { name: 'Integritetspolicy och Samtycke' })).toBeVisible();
  await expect(dialog.getByText('Röstanalys', { exact: true })).toBeVisible();
  await expect(dialog.getByText('consent.', { exact: false })).toHaveCount(0);

  for (const box of await dialog.getByRole('checkbox').all()) await box.check();
  await dialog.getByRole('button', { name: 'Godkänn och fortsätt' }).click();

  const body = (await saved).postDataJSON();
  expect(body).toMatchObject({ terms_of_service: true, privacy_policy: true, voice_processing_consent: true });
  await expect(dialog).toBeHidden();
});

test('leaves a user who has answered alone', async ({ page }) => {
  await signInWithMockApi(page);
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Integritetspolicy och Samtycke' })).toHaveCount(0);
});
