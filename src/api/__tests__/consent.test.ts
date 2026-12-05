/**
 * Tests for consent API functions.
 * Note: consent.ts uses `apiClient` (not `api`) from client.
 */
import { vi, describe, it, expect, beforeEach } from 'vitest';

vi.mock('../client', async (importOriginal) => ({
  unwrapApiResponse: (await importOriginal<typeof import('../client')>()).unwrapApiResponse,
  api: {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
  },
}));

vi.mock('../constants', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../constants')>()),
  API_ENDPOINTS: {
    CONSENT: {
      BASE: '/api/v1/consent',
    },
  },
}));

import { api } from '../client';
import {
  grantBulkConsents,
  getUserConsents,
  grantConsent,
  withdrawConsent,
  validateFeatureAccess,
  checkConsent,
  mapFrontendConsentsToBackend,
} from '../consent';

const mockApi = api as {
  get: ReturnType<typeof vi.fn>;
  post: ReturnType<typeof vi.fn>;
  delete: ReturnType<typeof vi.fn>;
};

describe('grantBulkConsents', () => {
  beforeEach(() => vi.clearAllMocks());

  it('posts bulk consents and returns response', async () => {
    const consents = { data_processing_consent: true, ai_analysis_consent: true, marketing_consent: false, terms_of_service: true, privacy_policy: true };
    const response = { success: true };
    mockApi.post.mockResolvedValueOnce({ data: response });

    const result = await grantBulkConsents(consents);
    expect(mockApi.post).toHaveBeenCalledWith(expect.any(String), consents);
    expect(result).toEqual(response);
  });

  it('throws on error', async () => {
    mockApi.post.mockRejectedValueOnce(new Error('Forbidden'));
    await expect(grantBulkConsents({ data_processing_consent: true, ai_analysis_consent: true, marketing_consent: false, terms_of_service: true, privacy_policy: true })).rejects.toThrow();
  });
});

describe('getUserConsents', () => {
  beforeEach(() => vi.clearAllMocks());

  it('unwraps the {success, data} envelope the backend answers with', async () => {
    const consents = { ai_processing: { required: true, status: { has_consent: false, granted_at: null } } };
    mockApi.get.mockResolvedValueOnce({ data: { success: true, data: consents, message: 'Samtycken hämtade' } });

    expect(await getUserConsents()).toEqual(consents);
  });

  it('returns user consents', async () => {
    const data = { consents: [{ type: 'data_processing', granted: true }] };
    mockApi.get.mockResolvedValueOnce({ data });

    const result = await getUserConsents();
    expect(result).toEqual(data);
  });

  it('throws on error', async () => {
    mockApi.get.mockRejectedValueOnce(new Error('Unauthorized'));
    await expect(getUserConsents()).rejects.toThrow();
  });
});

describe('grantConsent', () => {
  beforeEach(() => vi.clearAllMocks());

  it('posts to correct endpoint with version', async () => {
    const data = { type: 'data_processing', granted: true };
    mockApi.post.mockResolvedValueOnce({ data });

    const result = await grantConsent('data_processing', '1.0');
    expect(mockApi.post).toHaveBeenCalledWith(
      expect.stringContaining('data_processing'),
      { version: '1.0' }
    );
    expect(result).toEqual(data);
  });

  it('uses default version 1.0 when not provided', async () => {
    mockApi.post.mockResolvedValueOnce({ data: {} });

    await grantConsent('ai_processing');
    expect(mockApi.post).toHaveBeenCalledWith(expect.any(String), { version: '1.0' });
  });

  it('throws on error', async () => {
    mockApi.post.mockRejectedValueOnce(new Error('Failed'));
    await expect(grantConsent('data_processing')).rejects.toThrow();
  });
});

describe('withdrawConsent', () => {
  beforeEach(() => vi.clearAllMocks());

  it('sends delete to correct endpoint', async () => {
    const data = { type: 'data_processing', granted: false };
    mockApi.delete.mockResolvedValueOnce({ data });

    const result = await withdrawConsent('data_processing');
    expect(mockApi.delete).toHaveBeenCalledWith(expect.stringContaining('data_processing'));
    expect(result).toEqual(data);
  });

  it('throws on error', async () => {
    mockApi.delete.mockRejectedValueOnce(new Error('Conflict'));
    await expect(withdrawConsent('marketing')).rejects.toThrow();
  });
});

describe('validateFeatureAccess', () => {
  beforeEach(() => vi.clearAllMocks());

  it('gets feature validation', async () => {
    const data = { hasAccess: true, missingConsents: [] };
    mockApi.get.mockResolvedValueOnce({ data });

    const result = await validateFeatureAccess('voice-chat');
    expect(mockApi.get).toHaveBeenCalledWith(expect.stringContaining('voice-chat'));
    expect(result).toEqual(data);
  });

  it('throws on error', async () => {
    mockApi.get.mockRejectedValueOnce(new Error('Error'));
    await expect(validateFeatureAccess('feature')).rejects.toThrow();
  });
});

describe('checkConsent', () => {
  beforeEach(() => vi.clearAllMocks());

  it('gets consent check result', async () => {
    const data = { type: 'analytics', granted: true };
    mockApi.get.mockResolvedValueOnce({ data });

    const result = await checkConsent('analytics');
    expect(mockApi.get).toHaveBeenCalledWith(expect.stringContaining('analytics'));
    expect(result).toEqual(data);
  });

  it('throws on error', async () => {
    mockApi.get.mockRejectedValueOnce(new Error('Error'));
    await expect(checkConsent('analytics')).rejects.toThrow();
  });
});

describe('mapFrontendConsentsToBackend', () => {
  it('maps all fields correctly', () => {
    const result = mapFrontendConsentsToBackend({
      dataProcessing: true,
      aiAnalysis: true,
      storage: false,
      marketing: false,
      termsOfService: true,
      privacyPolicy: true,
    });

    expect(result.data_processing_consent).toBe(true);
    expect(result.ai_analysis_consent).toBe(true);
    expect(result.marketing_consent).toBe(false);
    expect(result.terms_of_service).toBe(true);
    expect(result.privacy_policy).toBe(true);
  });

  it('sends the voice processing answer', () => {
    const base = { dataProcessing: true, aiAnalysis: true, storage: true, marketing: false, termsOfService: true, privacyPolicy: true };
    expect(mapFrontendConsentsToBackend({ ...base, voiceProcessing: true }).voice_processing_consent).toBe(true);
    expect(mapFrontendConsentsToBackend({ ...base, voiceProcessing: false }).voice_processing_consent).toBe(false);
  });

  it('uses storage value for data_processing_consent when dataProcessing is false', () => {
    const result = mapFrontendConsentsToBackend({
      dataProcessing: false,
      aiAnalysis: false,
      storage: true,
      marketing: false,
    });

    expect(result.data_processing_consent).toBe(true);
  });

  it('defaults termsOfService to true when undefined', () => {
    const result = mapFrontendConsentsToBackend({
      dataProcessing: true,
      aiAnalysis: false,
      storage: false,
      marketing: false,
    });

    expect(result.terms_of_service).toBe(true);
  });

  it('defaults privacyPolicy to true when undefined', () => {
    const result = mapFrontendConsentsToBackend({
      dataProcessing: true,
      aiAnalysis: false,
      storage: false,
      marketing: false,
    });

    expect(result.privacy_policy).toBe(true);
  });

  it('respects explicit false for termsOfService', () => {
    const result = mapFrontendConsentsToBackend({
      dataProcessing: false,
      aiAnalysis: false,
      storage: false,
      marketing: false,
      termsOfService: false,
    });

    expect(result.terms_of_service).toBe(false);
  });
});
