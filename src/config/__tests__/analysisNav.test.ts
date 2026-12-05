/**
 * The analysis pages have one link and the old addresses still work.
 *
 * Was: the sidebar had six links to views showing the same mood numbers
 * (/daily-insights, /insights, /analytics, /mood/advanced, /mood/forecast,
 * /weekly-analysis); /mood/advanced was the same mood logger as /mood-basic.
 * Now: one link, "Analys & Insikter" to /analys. The old addresses redirect to
 * the matching tab, and /mood/advanced to the mood logger, so bookmarks and
 * the reminders already sent keep working.
 */
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { FREE_NAV_ITEMS, PREMIUM_NAV_ITEMS } from '../navItems';
import { ROUTES } from '../appRoutes';

const OLD = ['/daily-insights', '/insights', '/analytics', '/mood/advanced', '/mood/forecast', '/weekly-analysis'];
const app = readFileSync('src/App.tsx', 'utf8');

describe('analysis navigation', () => {
  it('the menus have one analysis link and none of the old ones', () => {
    const paths = [...FREE_NAV_ITEMS, ...PREMIUM_NAV_ITEMS].map((item) => item.path);
    expect(paths.filter((p) => OLD.includes(p))).toEqual([]);
    expect(paths.filter((p) => p === '/analys')).toHaveLength(1);
    expect([...FREE_NAV_ITEMS, ...PREMIUM_NAV_ITEMS].find((i) => i.path === '/analys')?.labelDefault).toBe('Analys & Insikter');
  });

  it('serves /analys and no longer the old pages', () => {
    const served = ROUTES.map((r) => r.path);
    expect(served).toContain('/analys');
    expect(served.filter((p) => OLD.includes(p))).toEqual([]);
  });

  it.each([
    ['/daily-insights', '/analys?flik=dagliga'],
    ['/insights', '/analys'],
    ['/weekly-analysis', '/analys?flik=vecka'],
    ['/analytics', '/analys?flik=humor'],
    ['/mood/forecast', '/analys?flik=prognos'],
    ['/mood/advanced', '/mood-basic'],
  ])('%s redirects to %s', (from, to) => {
    expect(app).toContain(`<Route path="${from}" element={<Navigate to="${to}" replace />} />`);
  });
});
