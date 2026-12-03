/**
 * "Anslut" opens the provider's sign-in page.
 *
 * The server answers { success, data: { authorizationUrl } } and the client
 * read response.data.authorization_url, which never exists: every connect
 * failed with "No authorization URL received", configured or not.
 */
import { describe, it, expect, vi } from 'vitest';

const { get } = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../../api/client', () => ({ api: { get, post: vi.fn(), delete: vi.fn() } }));
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));

import oauthHealthService from '../oauthHealthService';

describe('initiateOAuth', () => {
  it('opens the authorization address the server sends', async () => {
    get.mockResolvedValue({ data: { success: true, data: { authorizationUrl: 'https://accounts.example/auth', state: 's1' } } });
    const open = vi.spyOn(window, 'open').mockReturnValue(null);

    const result = await oauthHealthService.initiateOAuth('google_fit');

    expect(open).toHaveBeenCalledWith('https://accounts.example/auth', 'oauth_window', expect.any(String));
    expect(result.authorization_url).toBe('https://accounts.example/auth');
  });
});
