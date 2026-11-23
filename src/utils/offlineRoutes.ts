/**
 * Pages that need no server and are shown even without a connection.
 *
 * With no network the app replaces every page with an "offline" screen. The
 * crisis page is phone numbers and plain text: it is exactly what has to
 * stay reachable. The terms and the privacy policy are static as well.
 */
const OFFLINE_PATHS = ['/crisis', '/privacy', '/terms'];

export const isAvailableOffline = (pathname: string): boolean =>
  OFFLINE_PATHS.includes(pathname.replace(/\/+$/, '') || '/');
