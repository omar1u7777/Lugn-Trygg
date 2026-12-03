import axios from "axios";
import { tokenStorage } from "@/utils/secureStorage";
import { api } from "@/api/client";
import { isApiError } from "@/api/errors";
import { API_ENDPOINTS } from "@/api/constants";
import { logger } from "@/utils/logger";
import { getCsrfToken as getSharedCsrfToken, clearCsrfToken } from "./csrf";

// TypeScript interfaces for API responses
interface User {
  id: string;
  user_id?: string;
  email: string;
  name?: string;
  createdAt?: string;
  // Add additional user properties as needed
}

interface Referral {
  code: string;
  success?: boolean;
  message?: string;
}

interface LoginResponse {
  accessToken: string;
  user: User;
  userId: string;
}

/** Returned by loginUser when the account has 2FA enabled: no session is
 *  granted until the second factor is verified via verifyTwoFactor(). */
export interface TwoFactorRequired {
  requires2FA: true;
  pendingToken: string;
  userId: string;
  user: Partial<User>;
}

export type LoginResult = LoginResponse | TwoFactorRequired;

export const isTwoFactorRequired = (r: LoginResult): r is TwoFactorRequired =>
  (r as TwoFactorRequired).requires2FA === true;

interface RegisterResponse {
  user: User;
  referral?: Referral;
}

interface ApiError {
  message?: string;
  error?: string;
}

interface ExportDataResponse {
  success: boolean;
  filename: string;
}

// Custom error class for authentication errors
class AuthError extends Error {
  constructor(message: string, public statusCode?: number, public originalError?: unknown) {
    super(message);
    this.name = 'AuthError';
  }
}

// Thin facade over the centralized csrf.ts module for backward compatibility
export const csrfManager = {
  async getToken(): Promise<string> {
    const token = await getSharedCsrfToken();
    if (!token) {
      throw new AuthError("Failed to get CSRF token");
    }
    return token;
  },
  clear(): void {
    clearCsrfToken();
  },
};

// Helper function for extracting error messages and creating AuthError.
// Handles the unified ApiError contract from the api client interceptor as
// well as raw AxiosError from code that bypasses the shared client.
const createAuthError = (error: unknown, defaultMessage: string): AuthError => {
  let message = defaultMessage;
  let statusCode: number | undefined;

  if (isApiError(error)) {
    const data = error.data as ApiError | undefined;
    message = data?.message || data?.error || error.message || message;
    statusCode = error.status;
  } else if (axios.isAxiosError(error) && error.response?.data) {
    const data = error.response.data as ApiError;
    message = data.message || data.error || message;
    statusCode = error.response.status;
  } else if (error instanceof Error) {
    message = error.message;
  }

  return new AuthError(message, statusCode, error);
};

// localStorage keys that must survive logout (non-auth user preferences).
const PRESERVED_KEYS = ["consent_given"];
const PRESERVED_PREFIXES = ["onboarding_"];

// Utility functions for preserving non-auth data across logout.
const saveOnboardingData = (): Record<string, string> => {
  const keysToPreserve = Object.keys(localStorage).filter(key =>
    PRESERVED_PREFIXES.some(prefix => key.startsWith(prefix)) ||
    PRESERVED_KEYS.includes(key)
  );
  const saved: Record<string, string> = {};
  keysToPreserve.forEach(key => {
    const value = localStorage.getItem(key);
    if (value !== null) saved[key] = value;
  });
  return saved;
};

const restoreOnboardingData = (saved: Record<string, string>): void => {
  Object.entries(saved).forEach(([key, value]) => {
    localStorage.setItem(key, value);
  });
};

/**
 * Validates login response data
 * @param data - Response data from login API
 * @throws AuthError if data is invalid
 */
const validateLoginResponse = (data: unknown): LoginResponse => {
  if (!data || typeof data !== 'object') {
    throw new AuthError("Invalid login response format");
  }
  if (!(data as Record<string, unknown>).accessToken || typeof (data as Record<string, unknown>).accessToken !== 'string') {
    throw new AuthError("Login failed: Missing or invalid access token");
  }
  if (!(data as Record<string, unknown>).user || typeof (data as Record<string, unknown>).user !== 'object') {
    throw new AuthError("Login failed: Missing user data");
  }
  if (!(data as Record<string, unknown>).userId || typeof (data as Record<string, unknown>).userId !== 'string') {
    throw new AuthError("Login failed: Missing user ID");
  }
  return data as LoginResponse;
};

// Constants for retry logic
const MAX_LOGIN_RETRIES = 3;
const INITIAL_RETRY_DELAY_MS = 1000;

/**
 * Logs in a user with email and password with retry logic for network issues
 * @param email - User's email address
 * @param password - User's password
 * @returns Promise resolving to user data including tokens
 * @throws AuthError if login fails after all retries
 */
/**
 * Sign in to the shared, read-only demo account. The server holds its
 * credentials; the browser only gets the session.
 */
export const loginDemo = async (): Promise<LoginResponse> => {
  const response = await api.post(API_ENDPOINTS.AUTH.DEMO_LOGIN);
  const data = validateLoginResponse(response.data?.data || response.data);
  await tokenStorage.setAccessToken(data.accessToken);
  try {
    await csrfManager.getToken();
  } catch (csrfError) {
    logger.warn("Failed to fetch CSRF token after demo login", { csrfError });
  }
  return data;
};

export const loginUser = async (email: string, password: string): Promise<LoginResult> => {
  let lastError: unknown;

  for (let attempt = 1; attempt <= MAX_LOGIN_RETRIES; attempt++) {
    try {
      logger.debug(`LOGIN - Attempt ${attempt}/${MAX_LOGIN_RETRIES}`, { email });
      const response = await api.post(API_ENDPOINTS.AUTH.LOGIN, { email, password });

      // Backend returns: { success: true, message: "...", data: { accessToken, user, userId } }
      const responseData = response.data?.data || response.data;

      // 2FA gate: the account has 2FA enabled and no session was granted. Return
      // the pending token; the caller must collect a code and call verifyTwoFactor.
      if (responseData?.requires2FA === true && typeof responseData?.pendingToken === 'string') {
        logger.debug('LOGIN - 2FA required');
        return {
          requires2FA: true,
          pendingToken: responseData.pendingToken,
          userId: responseData.userId,
          user: responseData.user ?? {},
        };
      }

      const validatedData = validateLoginResponse(responseData);

      await tokenStorage.setAccessToken(validatedData.accessToken);

      // Fetch CSRF token after successful login
      try {
        await csrfManager.getToken();
      } catch (csrfError) {
        logger.warn("Failed to fetch CSRF token after login", { csrfError });
      }

      logger.debug(`LOGIN - Success on attempt ${attempt}`);
      return validatedData;
    } catch (error: unknown) {
      lastError = error;
      
      // Check if it's a timeout or network error that might be transient.
      // Works for both the unified ApiError (which mirrors axios's .response
      // shape) and raw AxiosError from non-interceptor paths.
      const transientCandidate = error as { code?: string; message?: string; response?: { status?: number } };
      const isRetryableError = (axios.isAxiosError(error) || isApiError(error)) && (
        transientCandidate.code === 'ECONNABORTED' ||
        transientCandidate.code === 'ETIMEDOUT' ||
        transientCandidate.message?.includes('timeout') ||
        transientCandidate.message?.includes('Network Error') ||
        transientCandidate.response?.status === 408 ||
        transientCandidate.response?.status === 504
      );
      
      if (!isRetryableError || attempt === MAX_LOGIN_RETRIES) {
        // Don't retry if it's not a network error or we've exhausted retries
        break;
      }
      
      // Calculate exponential backoff delay
      const delay = INITIAL_RETRY_DELAY_MS * Math.pow(2, attempt - 1);
      logger.warn(`LOGIN - Attempt ${attempt} failed, retrying in ${delay}ms...`, { 
        error: (error as Error).message,
        code: (error as { code?: string }).code 
      });
      
      await new Promise(resolve => setTimeout(resolve, delay));
    }
  }
  
  tokenStorage.clearTokens();
  throw createAuthError(lastError, "Inloggning misslyckades. Försök igen om en stund.");
};

/**
 * Registers a new user account
 * @param email - User's email address
 * @param password - User's password
 * @param name - Optional display name
 * @param referralCode - Optional referral code
 * @returns Promise resolving to user registration data
 * @throws AuthError if registration fails
 */
export const registerUser = async (
  email: string,
  password: string,
  name?: string,
  referralCode?: string,
  acceptTerms: boolean = true,
  acceptPrivacy: boolean = true
): Promise<RegisterResponse> => {
  try {
    const response = await api.post(API_ENDPOINTS.AUTH.REGISTER, {
      email,
      password,
      name,
      referral_code: referralCode || undefined,
      accept_terms: acceptTerms,
      accept_privacy: acceptPrivacy,
    });
    // Backend returns: { success: true, message: "...", data: { user: {...}, referral?: {...} } }
    const responseData = response.data?.data || response.data;

    if (!responseData || !responseData.user) {
      throw new AuthError("Registration failed: Invalid response data");
    }

    return responseData as RegisterResponse;
  } catch (error: unknown) {
    throw createAuthError(error, "Registration failed");
  }
};

/**
 * Logs out the current user and clears all stored data
 * @returns Promise that resolves when logout is complete
 */
export const logoutUser = async (): Promise<void> => {
  try {
    await api.post(API_ENDPOINTS.AUTH.LOGOUT);
  } catch (error: unknown) {
    logger.error("API Logout error", error);
  } finally {
    // Save onboarding status before clearing
    const savedOnboarding = saveOnboardingData();

    // Clear secure token storage
    tokenStorage.clearTokens();

    // Clear CSRF token
    csrfManager.clear();

    // Clear all localStorage except onboarding
    localStorage.clear();

    // Restore onboarding status
    restoreOnboardingData(savedOnboarding);
  }
};

/**
 * Refreshes the access token using backend-managed refresh cookie.
 * @returns Promise resolving to new access token or null if refresh fails
 */
export const refreshAccessToken = async (): Promise<string | null> => {
  try {
    const response = await api.post(API_ENDPOINTS.AUTH.REFRESH_TOKEN, {});

    const responseData = response.data?.data || response.data;

    if (responseData?.accessToken && typeof responseData.accessToken === 'string') {
      await tokenStorage.setAccessToken(responseData.accessToken);
      return responseData.accessToken;
    } else {
      logger.warn("Invalid refresh token response, logging out");
      await logoutUser();
      return null;
    }
  } catch (error: unknown) {
    logger.error("API Refresh Token error", error);
    return null;
  }
};

// Password Management Functions

/**
 * Resets user password via email
 * @param email - Email address to send reset link to
 * @returns Promise resolving to reset response data
 * @throws AuthError if password reset fails
 */
export const resetPassword = async (email: string): Promise<Record<string, unknown>> => {
  try {
    const response = await api.post(API_ENDPOINTS.AUTH.RESET_PASSWORD, { email });
    return response.data;
  } catch (error: unknown) {
    throw createAuthError(error, "Password reset failed");
  }
};

/**
 * Changes user email address
 * @param newEmail - New email address
 * @param password - Current password for verification
 * @returns Promise resolving to email change response
 * @throws AuthError if email change fails
 */
export const changeEmail = async (newEmail: string, password: string): Promise<Record<string, unknown>> => {
  try {
    const response = await api.post(API_ENDPOINTS.AUTH.CHANGE_EMAIL, {
      newEmail: newEmail,
      password
    });
    return response.data;
  } catch (error: unknown) {
    throw createAuthError(error, "Email change failed");
  }
};

/**
 * Changes user password
 * @param currentPassword - Current password
 * @param newPassword - New password
 * @returns Promise resolving to password change response
 * @throws AuthError if password change fails
 */
export const changePassword = async (currentPassword: string, newPassword: string): Promise<Record<string, unknown>> => {
  try {
    const response = await api.post(API_ENDPOINTS.AUTH.CHANGE_PASSWORD, {
      current_password: currentPassword,
      new_password: newPassword
    });
    return response.data;
  } catch (error: unknown) {
    throw createAuthError(error, "Password change failed");
  }
};

// Two-Factor Authentication Functions

/**
 * Sets up two-factor authentication
 * @returns Promise resolving to 2FA setup data
 * @throws AuthError if 2FA setup fails
 */
export const setup2FA = async (): Promise<Record<string, unknown>> => {
  try {
    const response = await api.post(API_ENDPOINTS.AUTH.SETUP_2FA, {
      method: "totp"
    });
    // Extract nested data from APIResponse wrapper { success, data, message }
    return response.data?.data || response.data;
  } catch (error: unknown) {
    throw createAuthError(error, "2FA setup failed");
  }
};

/**
 * Verifies and completes 2FA setup
 * @param code - Verification code from authenticator app
 * @returns Promise resolving to 2FA verification response
 * @throws AuthError if 2FA verification fails
 */
export const verify2FASetup = async (code: string): Promise<Record<string, unknown>> => {
  try {
    const response = await api.post(API_ENDPOINTS.AUTH.VERIFY_2FA_SETUP, {
      code
    });
    return response.data;
  } catch (error: unknown) {
    throw createAuthError(error, "2FA verification failed");
  }
};

/**
 * Completes login for a 2FA-enabled account by exchanging the short-lived
 * pending token (from loginUser's TwoFactorRequired result) plus a TOTP code
 * for a full session. On success the access token is stored and returned.
 */
export const verifyTwoFactor = async (pendingToken: string, code: string): Promise<LoginResponse> => {
  try {
    const response = await api.post(
      API_ENDPOINTS.AUTH.VERIFY_2FA,
      { method: 'totp', code },
      { headers: { Authorization: `Bearer ${pendingToken}` } }
    );
    const responseData = response.data?.data || response.data;
    const accessToken = responseData?.accessToken;
    if (!accessToken || typeof accessToken !== 'string') {
      throw new Error('2FA verification did not return a session');
    }
    await tokenStorage.setAccessToken(accessToken);
    try {
      await csrfManager.getToken();
    } catch (csrfError) {
      logger.warn('Failed to fetch CSRF token after 2FA', { csrfError });
    }
    return responseData as LoginResponse;
  } catch (error: unknown) {
    throw createAuthError(error, '2FA verification failed');
  }
};

// Account Management Functions

/**
 * Extracts filename from Content-Disposition header
 * @param contentDisposition - Header value
 * @returns Extracted filename or default
 */
const extractFilename = (contentDisposition: string | undefined): string => {
  if (!contentDisposition) return "user_data.json";

  const match = contentDisposition.match(/filename="(.+)"/);
  return match && match[1] ? match[1] : "user_data.json";
};

/**
 * Exports user data for download
 * @returns Promise resolving to export result with filename
 * @throws AuthError if data export fails
 */
export const exportUserData = async (): Promise<ExportDataResponse> => {
  try {
    const response = await api.get(API_ENDPOINTS.AUTH.EXPORT_DATA, {
      responseType: "blob"
    });

    const isBlob = response.data instanceof Blob || Object.prototype.toString.call(response.data) === '[object Blob]';
    if (!isBlob) {
      throw new AuthError("Invalid response data for export");
    }

    const url = window.URL.createObjectURL(response.data);
    const link = document.createElement("a");
    link.href = url;

    const filename = extractFilename(response.headers["content-disposition"]);

    link.setAttribute("download", filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);

    return { success: true, filename };
  } catch (error: unknown) {
    throw createAuthError(error, "Data export failed");
  }
};

/**
 * Deletes user account permanently
 * @param userId - User ID to delete
 * @returns Promise resolving to account deletion response
 * @throws AuthError if account deletion fails
 */
export const deleteAccount = async (userId: string, password: string): Promise<Record<string, unknown>> => {
  if (!userId || typeof userId !== 'string') {
    throw new AuthError("Invalid user ID provided for account deletion");
  }
  if (!password || typeof password !== 'string') {
    throw new AuthError("Password is required to delete account");
  }

  try {
    // Password sent in request body for re-authentication (prevents token-only deletion)
    const response = await api.delete(`${API_ENDPOINTS.AUTH.DELETE_ACCOUNT}/${userId}`, {
      data: { password },
    });
    return response.data;
  } catch (error: unknown) {
    throw createAuthError(error, "Account deletion failed");
  }
};