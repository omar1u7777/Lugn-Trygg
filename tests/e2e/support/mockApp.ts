import type { Page, Route } from '@playwright/test';

/**
 * Sign in and stand up a fake API, for specs that need only the frontend.
 *
 * The build calls the API on another origin with credentials, so a mocked
 * response needs what a real one carries: CORS headers, and an answer to the
 * preflight that names the headers the request asked for. Specs using this
 * should also set `serviceWorkers: 'block'`: requests the app's service worker
 * makes are not seen by page.route.
 */
export const fulfil = (route: Route, data: unknown) => {
  const request = route.request();
  const headers = {
    'access-control-allow-origin': 'http://localhost:3000',
    'access-control-allow-credentials': 'true',
    'access-control-allow-methods': 'GET, POST, PUT, DELETE, OPTIONS',
    'access-control-allow-headers': request.headers()['access-control-request-headers'] ?? 'authorization, content-type',
  };
  if (request.method() === 'OPTIONS') {
    return route.fulfill({ status: 204, headers });
  }
  return route.fulfill({
    status: 200, headers, contentType: 'application/json', body: JSON.stringify({ success: true, data }),
  });
};

const CONSENT_TYPES = ['terms_of_service', 'privacy_policy', 'data_processing', 'ai_processing', 'voice_processing'];

/** GET /api/v1/consent: every consent given, or every one unanswered. */
export const consentsAnswer = (answered: boolean) => Object.fromEntries(CONSENT_TYPES.map((type) => [type, {
  required: true, description: type, version: '1.0',
  status: answered
    ? { has_consent: true, granted_at: '2026-12-01T10:00:00Z', version: '1.0', withdrawn: false }
    : { has_consent: false, granted_at: null, version: null, withdrawn: false },
}]));

/**
 * An API that signs anyone in, for specs that go through the real login form:
 * login and refresh answer with a session, the consents are all given, and
 * everything else answers `{}`.
 */
export const mockApiForRealSignIn = async (page: Page, user = { id: 'e2e-user', email: 'e2e@example.com', name: 'Ljud Test' }) => {
  await page.addInitScript(() => localStorage.setItem('i18nextLng', 'sv'));
  await page.route('**/api/**', (route) => fulfil(route, {}));
  const session = { accessToken: 'e2e-access', userId: user.id, user: { ...user, user_id: user.id } };
  await page.route('**/api/v1/auth/login', (route) => fulfil(route, session));
  await page.route('**/api/v1/auth/refresh', (route) => fulfil(route, session));
  await page.route('**/api/v1/dashboard/csrf-token', (route) => fulfil(route, { csrfToken: 'e2e-csrf' }));
  await page.route('**/api/v1/consent', (route) => fulfil(route, consentsAnswer(true)));
};

/**
 * A premium user, signed in through the loopback-only e2e hooks, and an API
 * that answers `{}` — except the consents, which are all given so the consent
 * dialog stays shut. Pass `consentsAnswered: false` to have it open.
 */
export const signInWithMockApi = async (page: Page, { consentsAnswered = true } = {}) => {
  await page.addInitScript(() => {
    localStorage.setItem('__e2e_test_auth__', JSON.stringify({
      token: 'e2e-token',
      user: { user_id: 'e2e-user', email: 'e2e@example.com', displayName: 'Ljud Test' },
    }));
    localStorage.setItem('__e2e_test_tier__', 'premium');
    localStorage.setItem('i18nextLng', 'sv');
  });
  await page.route('**/api/**', (route) => fulfil(route, {}));
  // Registered after the catch-all, so they win for these paths.
  await page.route('**/api/v1/dashboard/csrf-token', (route) => fulfil(route, { csrfToken: 'e2e-csrf' }));
  await page.route('**/api/v1/consent', (route) => fulfil(
    route, route.request().method() === 'GET' ? consentsAnswer(consentsAnswered) : { granted: [], failed: [] },
  ));
};
