import { useState, useCallback, useRef } from "react"
import { useTranslation } from 'react-i18next';
import { Link } from "react-router-dom";
import { ArrowRightStartOnRectangleIcon } from '@heroicons/react/24/outline';
import { logger } from '../../utils/logger';
import { loginUser, loginDemo, api } from "../../api/index";
import { isTwoFactorRequired, verifyTwoFactor } from "../../api/auth";
import { API_ENDPOINTS } from "../../api/constants";
import { isDemoLoginEnabled } from "../../config/env";
import { useAuth } from "../../contexts/AuthContext";
import { loadFirebaseAuthBundle } from "../../services/lazyFirebase";
import ForgotPassword from "./ForgotPassword";
import { Input } from "../ui/tailwind/Input";
import { PasswordInput } from "../ui/tailwind/PasswordInput";
import { Button } from "../ui/tailwind/Button";
import { Alert } from "../ui/tailwind/Feedback";
import { Typography } from "../ui/tailwind/Typography";
import { Divider } from "../ui/tailwind/Display";
import { LoadingSpinner } from "../LoadingStates";
import { useAccessibility } from "../../hooks/useAccessibility";
import { extractErrorMessage as extractApiErrorMessage } from '../../api/errorMessage';
// ScreenReaderAnnouncer removed — announcements handled by useAccessibility hook

// Constants for messages and strings
const DEMO_UNAVAILABLE = 'Demon är inte tillgänglig just nu. Försök igen senare.';

const MESSAGES = {
  LOGIN_SUCCESS: "Inloggning lyckades",
  LOGIN_FAILED: "Inloggning misslyckades",
  GOOGLE_LOGIN_SUCCESS: "Google-inloggning lyckades",
  GOOGLE_LOGIN_FAILED: "Google-inloggning misslyckades",
  DEFAULT_ERROR: "Ett fel uppstod vid inloggning",
  LOGGING_IN: "Loggar in...",
  LOGGING_IN_GOOGLE: "Loggar in med Google...",
  INVALID_EMAIL: "Ange en giltig e-postadress",
  PASSWORD_REQUIRED: "Lösenord är obligatoriskt",
} as const;

// Helper function to extract error message from API errors
const extractErrorMessage = (err: unknown): string => {
  // Handle network timeout specifically
  if (err && typeof err === "object" && "message" in err) {
    const message = (err as { message?: string }).message || "";
    if (message.includes("timeout") || message.includes("ECONNABORTED")) {
      return "Servern svarar inte just nu. Försök igen om några sekunder eller kontrollera din internetanslutning.";
    }
    if (message.includes("Network Error")) {
      return "Kunde inte ansluta till servern. Kontrollera att du har internetanslutning.";
    }
  }
  
  // Handle Firebase popup blocked error
  if (err && typeof err === "object" && "code" in err) {
    const code = (err as { code?: string }).code;
    if (code === "auth/popup-blocked") {
      return "Popup blockerad av webbläsaren. Tillåt popups för denna webbplats eller använd e-postinloggning istället.";
    }
    if (code === "auth/popup-closed-by-user") {
      return "Inloggningsfönstret stängdes. Försök igen.";
    }
    if (code === "auth/cancelled-popup-request") {
      return "Inloggningsfönstret avbröts. Försök igen.";
    }
    if (code === "auth/redirect-cancelled-by-user") {
      return "Omdirigering avbröts. Försök igen.";
    }
  }
  
  // Reading data.error alone showed the user machine codes like
  // UNAUTHORIZED; the sentence is in data.message for APIResponse errors and
  // in data.error only for the middleware shape.
  const fromResponse = extractApiErrorMessage(err, '');
  if (fromResponse) {
    return fromResponse;
  }
  // Our API layer throws Errors whose message is already user-facing text.
  if (err instanceof Error) {
    return err.message;
  }
  return MESSAGES.DEFAULT_ERROR;
};

const LoginForm = () => {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [showForgotPassword, setShowForgotPassword] = useState(false);
  const [validationErrors, setValidationErrors] = useState<{ email?: string; password?: string }>({});
  // 2FA gate: set when the account requires a second factor. Holds the
  // short-lived pending token that verifyTwoFactor exchanges for a session.
  const [pending2FA, setPending2FA] = useState<{ pendingToken: string; email: string } | null>(null);
  const [twoFactorCode, setTwoFactorCode] = useState("");
  const forgotPasswordButtonRef = useRef<HTMLButtonElement>(null);
  
  const { login } = useAuth();
  const { announceToScreenReader } = useAccessibility();

  // Redirect result handler removed — now using signInWithPopup flow

  // Focus management for forgot password modal
  const handleCloseForgotPassword = () => {
    setShowForgotPassword(false);
    // Return focus to the button that opened the modal
    forgotPasswordButtonRef.current?.focus();
  };

  // ✅ Memoize handlers för bättre performance
  const handleEmailChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setEmail(e.target.value);
  }, []);

  // Validation function
  const validateForm = (): boolean => {
    const errors: { email?: string; password?: string } = {};
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

    if (!email.trim()) {
      errors.email = MESSAGES.INVALID_EMAIL;
    } else if (!emailRegex.test(email)) {
      errors.email = MESSAGES.INVALID_EMAIL;
    }

    if (!password.trim()) {
      errors.password = MESSAGES.PASSWORD_REQUIRED;
    }

    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (loading) return; // Prevent multiple submissions

    if (!validateForm()) {
      announceToScreenReader("Formuläret innehåller fel. Korrigera och försök igen.", "assertive");
      return;
    }

    logger.debug('LOGIN - Form submitted', { email });
    setLoading(true);
    setError("");
    setValidationErrors({});

    announceToScreenReader(MESSAGES.LOGGING_IN, "polite");

    try {
      logger.debug('LOGIN - Calling loginUser API...');
      const data = await loginUser(email, password);

      // 2FA-enabled account: no session yet. Switch to the code-entry step.
      if (isTwoFactorRequired(data)) {
        logger.debug('LOGIN - 2FA required, awaiting code');
        setPending2FA({ pendingToken: data.pendingToken, email: data.user.email || email });
        announceToScreenReader("Ange din tvåfaktorskod", "polite");
        return;
      }

      logger.debug('LOGIN - Success', { userId: data.userId });
      login(data.accessToken, {
        user_id: data.userId,
        email: data.user.email || email,
        name: data.user.name,
        createdAt: data.user.createdAt,
      });
      announceToScreenReader(MESSAGES.LOGIN_SUCCESS, "polite");
    } catch (err: unknown) {
      logger.error('LOGIN - Failed:', err);
      const errorMessage = extractErrorMessage(err);
      setError(errorMessage);
      announceToScreenReader(`${MESSAGES.LOGIN_FAILED}: ${errorMessage}`, "assertive");
    } finally {
      setLoading(false);
    }
  };

  const handleVerify2FA = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pending2FA || loading) return;
    setLoading(true);
    setError("");
    try {
      const data = await verifyTwoFactor(pending2FA.pendingToken, twoFactorCode.trim());
      login(data.accessToken, {
        user_id: data.userId,
        email: data.user?.email || pending2FA.email,
        name: data.user?.name,
        createdAt: data.user?.createdAt,
      });
      announceToScreenReader(MESSAGES.LOGIN_SUCCESS, "polite");
    } catch (err: unknown) {
      const errorMessage = extractErrorMessage(err);
      setError(errorMessage);
      announceToScreenReader(`${MESSAGES.LOGIN_FAILED}: ${errorMessage}`, "assertive");
    } finally {
      setLoading(false);
    }
  };

  const handleDemoLogin = async () => {
    if (loading) return;
    setLoading(true);
    setError("");
    setValidationErrors({});
    announceToScreenReader(MESSAGES.LOGGING_IN, "polite");
    try {
      const data = await loginDemo();
      login(data.accessToken, {
        user_id: data.userId,
        email: data.user.email,
        name: data.user.name,
        demo: true,
      });
      announceToScreenReader(MESSAGES.LOGIN_SUCCESS, "polite");
    } catch (err: unknown) {
      logger.error('Demo login failed:', err);
      setError(DEMO_UNAVAILABLE);
      announceToScreenReader(`${MESSAGES.LOGIN_FAILED}: ${DEMO_UNAVAILABLE}`, "assertive");
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleSignIn = async () => {
    if (loading) return; // Prevent multiple submissions

    logger.debug('LOGIN - Google sign-in initiated');
    setLoading(true);
    setError("");
    setValidationErrors({});

    announceToScreenReader(MESSAGES.LOGGING_IN_GOOGLE, "polite");

    try {
      const { firebaseAuth, authModule } = await loadFirebaseAuthBundle();
      const { GoogleAuthProvider, signInWithPopup } = authModule;

      const provider = new GoogleAuthProvider();
      provider.setCustomParameters({ prompt: 'select_account' });

      const result = await signInWithPopup(firebaseAuth, provider);
      const user = result.user;
      const idToken = await user.getIdToken();
      const response = await api.post(API_ENDPOINTS.AUTH.GOOGLE_LOGIN, { id_token: idToken });
      const data = response.data?.data || response.data;
      login(data.accessToken, {
        user_id: data.userId,
        email: data.user?.email ?? user.email ?? '',
        name: data.user?.name,
        createdAt: data.user?.createdAt,
      });
      announceToScreenReader(MESSAGES.GOOGLE_LOGIN_SUCCESS, "polite");
    } catch (err: unknown) {
      logger.error('Google sign-in error:', err);
      const errorMessage = extractErrorMessage(err);
      setError(errorMessage);
      announceToScreenReader(`${MESSAGES.GOOGLE_LOGIN_FAILED}: ${errorMessage}`, "assertive");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div 
      className="w-full"
      aria-labelledby="login-title"
    >
        <div className="text-center mb-6 sm:mb-8">
          <Typography
            variant="caption"
            className="inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs uppercase tracking-[0.14em] bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200 mb-3"
          >
            {t('loginForm.secureLogin', 'Säker inloggning')}
          </Typography>
          <Typography
            id="login-title"
            variant="h4"
            className="p-1.5 flex justify-center items-center gap-1.5 font-bold text-2xl sm:text-3xl text-slate-900 dark:text-gray-100"
            color="text.primary"
          >
            <span className="text-2xl" aria-hidden="true">
              🔐
            </span>
            {t('loginForm.loginTitle', 'Logga in')}
          </Typography>
          <Typography
            variant="body2"
            color="text.secondary"
            className="mt-2 text-sm sm:text-base text-slate-600 dark:text-slate-300"
          >
            {t('loginForm.welcomeBack', 'Välkommen tillbaka. Logga in för att fortsätta där du slutade.')}
          </Typography>
        </div>

        {error && (
          <Alert
            id="login-error"
            variant="error"
            role="alert"
            aria-live="assertive"
            className="mb-6"
          >
            {error}
          </Alert>
        )}

        {pending2FA ? (
          <LoadingSpinner isLoading={loading} message="Verifierar...">
            <form
              onSubmit={handleVerify2FA}
              className="flex flex-col gap-4 sm:gap-5 md:gap-6"
              role="form"
              aria-label="Tvåfaktorsautentisering"
            >
              <Typography variant="body2" className="text-slate-600 dark:text-slate-300">
                {t('loginForm.twoFactorPrompt', 'Ange den 6-siffriga koden från din autentiseringsapp.')}
              </Typography>
              <Input
                label={t('loginForm.twoFactorCodeLabel', '🔐 Verifieringskod')}
                id="twoFactorCode"
                data-testid="login-2fa-input"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                value={twoFactorCode}
                onChange={(e) => setTwoFactorCode(e.target.value)}
                placeholder="123456"
                required
                disabled={loading}
              />
              <Button type="submit" disabled={loading || twoFactorCode.trim().length < 6} fullWidth>
                {t('loginForm.verifyButton', 'Verifiera')}
              </Button>
              <Button
                type="button"
                variant="ghost"
                onClick={() => { setPending2FA(null); setTwoFactorCode(""); setError(""); }}
                disabled={loading}
                fullWidth
              >
                {t('common.cancel', 'Avbryt')}
              </Button>
            </form>
          </LoadingSpinner>
        ) : (
        <LoadingSpinner isLoading={loading} message="Loggar in...">
          <form
            onSubmit={handleSubmit}
            className="flex flex-col gap-4 sm:gap-5 md:gap-6"
            role="form"
            aria-labelledby="login-title"
          >
            <div>
             <Input
               label={t('loginForm.emailLabel', '📧 E-postadress')}
               id="email"
               name="email"
               autoComplete="username"
               data-testid="login-email-input"
                type="email"
                value={email}
                onChange={handleEmailChange}
                placeholder={t('loginForm.emailPlaceholder', 'Ange din e-postadress')}
                required
                disabled={loading}
                aria-describedby={error || validationErrors.email ? "login-error email-error" : undefined}
                aria-invalid={!!(error || validationErrors.email)}
              />
              {validationErrors.email && (
                <Typography id="email-error" variant="body2" color="error" className="mt-1 text-sm">
                  {validationErrors.email}
                </Typography>
              )}
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-gray-900 dark:text-gray-100"
              >
                <span className="text-primary" aria-hidden="true">
                  🔒
                </span>
                {t('loginForm.passwordLabel', 'Lösenord')}
                {/*
                  The e-mail field goes through the shared Input, which renders
                  this marker from its `required` prop. The password field is a
                  hand-written label and had none — so the form marked one of
                  two mandatory fields, which reads as the other being optional.
                  Same markup as Input's, deliberately.
                */}
                <span
                  className="text-error-500 ml-1"
                  aria-label={t('common.requiredField', 'obligatoriskt fält')}
                >
                  *
                </span>
              </label>
              <PasswordInput
                id="password"
                name="password"
                autoComplete="current-password"
                value={password}
                onChange={setPassword}
                placeholder={t('loginForm.passwordPlaceholder', 'Ange ditt lösenord')}
                required
                disabled={loading}
                error={validationErrors.password}
                dataTestId="login-password-input"
                ariaDescribedBy={error || validationErrors.password ? "login-error password-error" : undefined}
                ariaInvalid={!!(error || validationErrors.password)}
              />
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              fullWidth
              loading={loading}
              disabled={loading}
              data-testid="login-submit-button"
              className="min-h-[46px] sm:min-h-[50px] font-semibold"
            >
              <ArrowRightStartOnRectangleIcon className="w-5 h-5 mr-2" aria-hidden="true" />
              {t('loginForm.loginButton', 'Logga in')}
            </Button>
          </form>
        </LoadingSpinner>
        )}

        <Divider className="my-6 sm:my-8">
          <Typography variant="body2" color="text.secondary" fontWeight="medium">
            {t('loginForm.or', 'eller')}
          </Typography>
        </Divider>

        <Button
          variant="outline"
          size="lg"
          fullWidth
          onClick={handleGoogleSignIn}
          disabled={loading}
          data-testid="login-google-button"
          className="p-3 sm:p-3.5 flex justify-center items-center gap-2 min-h-[46px] sm:min-h-[50px] border-slate-300 dark:border-slate-600 text-slate-700 dark:text-slate-100"
        >
          <svg style={{ width: "20px", height: "20px" }} viewBox="0 0 24 24" aria-hidden="true">
            <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
            <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
            <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
            <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
          </svg>
          {t('loginForm.googleSignIn', 'Fortsätt med Google')}
        </Button>

        {isDemoLoginEnabled() && (
          <Button
            variant="ghost"
            size="lg"
            fullWidth
            onClick={handleDemoLogin}
            disabled={loading}
            data-testid="login-demo-button"
            className="mt-3 min-h-[46px] sm:min-h-[50px]"
          >
            {t('loginForm.demoButton', 'Testa demo (1-klick)')}
          </Button>
        )}

        <div className="flex flex-col gap-3 sm:gap-4 text-center mt-6 sm:mt-8">
          <Typography variant="body2" color="text.secondary" className="text-sm sm:text-base">
            {t('loginForm.noAccount', 'Har du inget konto?')}{" "}
            <Link
              to="/register"
              className="text-primary-700 dark:text-primary-300 font-semibold no-underline hover:underline focus:outline-hidden focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 rounded-sm"
              data-testid="login-register-link"
              aria-label={t('loginForm.goToRegister', 'Gå till registreringssidan')}
            >
              {t('loginForm.registerHere', 'Registrera dig här')}
            </Link>
          </Typography>
          <button
            ref={forgotPasswordButtonRef}
            type="button"
            onClick={() => setShowForgotPassword(true)}
            disabled={loading}
            data-testid="login-forgot-password-button"
            className="text-sm sm:text-base font-semibold text-primary-700 dark:text-primary-300 bg-transparent border-none cursor-pointer hover:underline focus:outline-hidden focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 rounded-sm disabled:opacity-50 disabled:cursor-not-allowed min-h-[44px] flex items-center justify-center"
            aria-label={t('loginForm.openForgotPassword', 'Öppna glömt lösenord-dialog')}
            aria-haspopup="dialog"
          >
            {t('loginForm.forgotPassword', 'Glömt lösenord?')}
          </button>
          <nav
            aria-label={t('loginForm.legalLinksLabel', 'Juridisk information')}
            className="flex justify-center gap-4 text-xs sm:text-sm"
            data-testid="login-legal-links"
          >
            <Link
              to="/privacy"
              className="text-slate-500 dark:text-slate-400 hover:underline focus:outline-hidden focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 rounded-sm"
            >
              {t('loginForm.privacyLink', 'Integritetspolicy')}
            </Link>
            <Link
              to="/terms"
              className="text-slate-500 dark:text-slate-400 hover:underline focus:outline-hidden focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 rounded-sm"
            >
              {t('loginForm.termsLink', 'Användarvillkor')}
            </Link>
          </nav>
        </div>

      {/* Forgot Password Modal */}
      {showForgotPassword && (
        <ForgotPassword
          onClose={handleCloseForgotPassword}
          onSuccess={handleCloseForgotPassword}
        />
      )}
    </div>
  );
};

export default LoginForm;
