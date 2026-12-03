import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import { isAvailableOffline } from "./utils/offlineRoutes";
import { useEffect, useState, Suspense } from "react";
import { useTranslation } from "react-i18next";
import ProtectedRoute from "./components/Layout/ProtectedRoute";
import { usePageTracking } from "./hooks/useAnalytics";
import { LoadingSpinner } from "./components/LoadingStates";
import ErrorBoundary from "./components/ErrorBoundary";
import { FeatureErrorBoundary } from "./features/shared/FeatureErrorBoundary";
import { PremiumGate } from "./components/PremiumGate";
import { ROUTES, type RouteDefinition } from "./config/appRoutes";
import AuthEntryLayout from "./components/Layout/AuthEntryLayout";
import NotFoundPage from "./pages/NotFoundPage";
import { lazyWithRetry } from "./utils/performance";

const ProtectedAppShell = lazyWithRetry(() => import("./components/Layout/ProtectedAppShell"));
const PrivacyPolicyPage = lazyWithRetry(() => import("./components/Legal/LegalPages").then((m) => ({ default: m.PrivacyPolicyPage })));
const TermsPage = lazyWithRetry(() => import("./components/Legal/LegalPages").then((m) => ({ default: m.TermsPage })));

const AUTH_ROUTE_PATHS = new Set(["/", "/login", "/register"]);

const renderRouteElement = (route: RouteDefinition) => {
    let element = <route.component />;

    if (route.feature) {
        element = (
            <PremiumGate feature={route.feature} title={route.featureTitle}>
                {element}
            </PremiumGate>
        );
    }

    // Wrap each feature in its own error boundary so failures don't crash the app
    const featureName = route.path.replace(/^\//, '') || 'root';
    element = (
        <FeatureErrorBoundary featureName={featureName}>
            {element}
        </FeatureErrorBoundary>
    );

    // Outside the boundary and the premium gate, so the page has its main
    // heading in every state, including when the feature fails to load.
    if (route.heading) {
        element = (
            <>
                <h1 className="sr-only">{route.heading}</h1>
                {element}
            </>
        );
    }

    if (route.protected || route.requireAdmin) {
        element = (
            <ProtectedRoute requireAdmin={route.requireAdmin}>
                {element}
            </ProtectedRoute>
        );
    }

    return element;
};

function App() {
    const { t, i18n } = useTranslation();
    const location = useLocation();
    // CRITICAL FIX: Use lazy initializer to prevent TDZ errors
    const [offlineMode, setOfflineMode] = useState<boolean>(() => {
        if (typeof navigator !== 'undefined') {
            return !navigator.onLine;
        }
        return false;
    });

    usePageTracking();

    useEffect(() => {
        const dir = i18n.dir();
        if (typeof document !== 'undefined') {
            document.documentElement.dir = dir;
            document.body.dir = dir;
            document.documentElement.lang = i18n.language;
        }
    }, [i18n.language, i18n]);

    useEffect(() => {
        const handleOfflineStatus = () => setOfflineMode(!navigator.onLine);

        setOfflineMode(!navigator.onLine);

        window.addEventListener("online", handleOfflineStatus);
        window.addEventListener("offline", handleOfflineStatus);

        return () => {
            window.removeEventListener("online", handleOfflineStatus);
            window.removeEventListener("offline", handleOfflineStatus);
        };
    }, []);

    if (offlineMode && !isAvailableOffline(location.pathname)) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-linear-to-br from-slate-100 to-slate-200 dark:from-slate-900 dark:to-slate-800 px-4">
                <div className="text-center max-w-md mx-auto">
                    <div className="text-6xl mb-6">📡</div>
                    <h2 className="text-3xl font-bold text-slate-900 dark:text-slate-100 mb-4">
                        {t('common.offlineTitle')}
                    </h2>
                    <p className="text-slate-600 dark:text-slate-400 mb-8 text-lg">
                        {t('common.offlineMessage')}
                    </p>
                    <button
                        onClick={() => window.location.reload()}
                        className="btn btn-primary px-8 py-3 text-lg font-semibold"
                    >
                        <span className="mr-2">🔄</span>
                        {t('common.retry')}
                    </button>
                </div>
            </div>
        );
    }

    const authRoutes = ROUTES.filter(route => AUTH_ROUTE_PATHS.has(route.path));
    const appRoutes = ROUTES.filter(route => !AUTH_ROUTE_PATHS.has(route.path));

    return (
        <ErrorBoundary>
            <Suspense fallback={<LoadingSpinner isLoading={true} />}>
                <Routes>
                    <Route element={<AuthEntryLayout />}>
                        {authRoutes.map((route) => (
                            <Route
                                key={route.path}
                                path={route.path}
                                element={<route.component />}
                            />
                        ))}
                    </Route>

                    <Route element={<ProtectedAppShell />}>
                        {appRoutes.map((route) => (
                            <Route
                                key={route.path}
                                path={route.path}
                                element={renderRouteElement(route)}
                            />
                        ))}
                    </Route>

                    {/* Redirect old /voice-chat to unified /ai-chat */}
                    <Route path="/voice-chat" element={<Navigate to="/ai-chat" replace />} />
                    {/* The analysis pages are tabs of /analys now; old links land on their tab. */}
                    <Route path="/daily-insights" element={<Navigate to="/analys?flik=dagliga" replace />} />
                    <Route path="/insights" element={<Navigate to="/analys" replace />} />
                    <Route path="/weekly-analysis" element={<Navigate to="/analys?flik=vecka" replace />} />
                    <Route path="/analytics" element={<Navigate to="/analys?flik=humor" replace />} />
                    <Route path="/mood/forecast" element={<Navigate to="/analys?flik=prognos" replace />} />
                    {/* Was the same mood logger as /mood-basic, without the recent logs. */}
                    <Route path="/mood/advanced" element={<Navigate to="/mood-basic" replace />} />
                    {/* /settings was a 404 that people typed or followed (UI audit N-3, N-5). */}
                    <Route path="/settings" element={<Navigate to="/profile?tab=appearance" replace />} />
                    {/* The terms and the privacy policy, open to someone who has no
                        account yet. /privacy used to redirect into the signed-in
                        profile, so the documents a new user accepts could not be read. */}
                    <Route path="/privacy" element={<PrivacyPolicyPage />} />
                    <Route path="/terms" element={<TermsPage />} />

                    <Route path="*" element={<NotFoundPage />} />
                </Routes>
            </Suspense>
        </ErrorBoundary>
    );
}

export default App;
