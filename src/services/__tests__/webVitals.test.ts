/**
 * Web Vitals are reported through the web-vitals on* API, with INP in place of FID.
 *
 * Was: analytics.ts and performanceMonitor.ts called getCLS/getFID/getFCP/
 * getLCP/getTTFB. Those were removed in web-vitals 4, and FID itself in 5,
 * so on a current web-vitals no metric would be reported at all.
 * Now: both files call onCLS/onFCP/onLCP/onTTFB and onINP. INP is reported
 * under the name "INP" in milliseconds, and the performance monitor checks it
 * against its own budget.
 */
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest';

type Report = (metric: { name: string; value: number; rating: string }) => void;

const vitals = vi.hoisted(() => {
  const callbacks: Record<string, (metric: unknown) => void> = {};
  const register = (name: string) => vi.fn((callback: (metric: unknown) => void) => {
    callbacks[name] = callback;
  });
  return {
    callbacks,
    module: {
      onCLS: register('CLS'),
      onFCP: register('FCP'),
      onINP: register('INP'),
      onLCP: register('LCP'),
      onTTFB: register('TTFB'),
    },
  };
});

vi.mock('web-vitals', () => vitals.module);
vi.mock('../../utils/logger', () => ({
  logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() },
}));

const flushDynamicImport = () => new Promise((resolve) => setTimeout(resolve, 0));
const report = (name: string, value: number) =>
  (vitals.callbacks[name] as Report)({ name, value, rating: 'good' });

describe('web vitals reporting', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.clearAllMocks();
    for (const key of Object.keys(vitals.callbacks)) delete vitals.callbacks[key];
    vi.stubEnv('VITE_FORCE_ANALYTICS', 'true');
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('analytics registers every on* callback and reports INP in ms', async () => {
    const { analytics, initializeAnalytics } = await import('../analytics');
    const performance = vi.spyOn(analytics, 'performance');

    initializeAnalytics();
    await flushDynamicImport();

    for (const register of Object.values(vitals.module)) expect(register).toHaveBeenCalledTimes(1);
    report('INP', 180);
    expect(performance).toHaveBeenCalledWith({ name: 'INP', value: 180, unit: 'ms', category: 'web-vitals' });
  });

  it('the performance monitor registers every on* callback and checks INP against its budget', async () => {
    const { analytics } = await import('../analytics');
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring } = await import('../performanceMonitor');
    const track = vi.spyOn(analytics, 'track');

    initializePerformanceMonitoring();
    await flushDynamicImport();

    for (const register of Object.values(vitals.module)) expect(register).toHaveBeenCalledTimes(1);
    report('INP', 450);
    expect(track).toHaveBeenCalledWith('Performance Budget Exceeded', expect.objectContaining({
      resource: 'interaction-to-next-paint', actual: 450,
    }));
    cleanupPerformanceMonitoring();
  });
});
