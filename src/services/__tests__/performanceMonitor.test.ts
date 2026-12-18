/**
 * What the performance monitor reports, and that it cleans up after itself.
 *
 * Was: no test imported performanceMonitor.ts, so its observers, budgets and
 * listeners ran untested.
 * Now: each tracker is driven through stubbed browser APIs and its reports
 * are checked: navigation and resource timings, resource budgets, clicks and
 * form submits, memory, the initial page load, custom marks and measures, and
 * the removal of every listener and timer on cleanup.
 */
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest';

vi.mock('web-vitals', () => ({
  onCLS: vi.fn(), onFCP: vi.fn(), onINP: vi.fn(), onLCP: vi.fn(), onTTFB: vi.fn(),
}));
vi.mock('../../utils/logger', () => ({
  logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() },
}));

type ObserverCallback = (list: { getEntries: () => unknown[] }) => void;

const observers: Record<string, ObserverCallback> = {};
const disconnects: string[] = [];

class FakePerformanceObserver {
  private type = '';
  constructor(private readonly callback: ObserverCallback) {}
  observe({ entryTypes }: { entryTypes: string[] }) {
    this.type = entryTypes[0];
    observers[this.type] = this.callback;
  }
  disconnect() {
    disconnects.push(this.type);
  }
}

const emit = (type: string, entries: unknown[]) => observers[type]({ getEntries: () => entries });

async function load() {
  const { analytics } = await import('../analytics');
  const monitor = await import('../performanceMonitor');
  return {
    ...monitor,
    performanceSpy: vi.spyOn(analytics, 'performance'),
    trackSpy: vi.spyOn(analytics, 'track'),
    interactionSpy: vi.spyOn(analytics.business, 'userInteraction'),
  };
}

describe('performance monitor', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.clearAllMocks();
    for (const key of Object.keys(observers)) delete observers[key];
    disconnects.length = 0;
    vi.stubGlobal('PerformanceObserver', FakePerformanceObserver);
    vi.stubGlobal('requestIdleCallback', (callback: () => void) => callback());
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('reports navigation timing, DNS and TCP from a navigation entry', async () => {
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring, performanceSpy } = await load();
    initializePerformanceMonitoring();

    emit('navigation', [{
      fetchStart: 0, loadEventEnd: 900,
      domainLookupStart: 10, domainLookupEnd: 40,
      connectStart: 40, connectEnd: 100,
    }]);

    expect(performanceSpy).toHaveBeenCalledWith({ name: 'Navigation Timing', value: 900, unit: 'ms', category: 'navigation' });
    expect(performanceSpy).toHaveBeenCalledWith({ name: 'DNS Lookup', value: 30, unit: 'ms', category: 'navigation' });
    expect(performanceSpy).toHaveBeenCalledWith({ name: 'TCP Connection', value: 60, unit: 'ms', category: 'navigation' });
    cleanupPerformanceMonitoring();
  });

  it('reports slow and large resources and flags the JS budget once it is exceeded', async () => {
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring, performanceMonitor, performanceSpy, trackSpy } = await load();
    initializePerformanceMonitoring();

    emit('resource', [{ name: 'https://example.test/app.js', requestStart: 0, responseEnd: 800, transferSize: 600 * 1024 }]);

    expect(performanceSpy).toHaveBeenCalledWith({ name: 'Slow Resource', value: 800, unit: 'ms', category: 'resource' });
    expect(performanceSpy).toHaveBeenCalledWith({ name: 'Large Resource', value: 600, unit: 'kb', category: 'resource' });
    expect(trackSpy).toHaveBeenCalledWith('Performance Budget Exceeded', expect.objectContaining({ resource: 'total-js-size', actual: 600 }));
    expect(performanceMonitor.isPerformanceGood()).toBe(false);
    expect(performanceMonitor.getBudgetsStatus().find(b => b.resource === 'total-js-size')).toMatchObject({ current: 600, exceeded: true });
    cleanupPerformanceMonitoring();
  });

  it('adds CSS and image sizes to their own budgets without reporting small, fast files', async () => {
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring, performanceMonitor, performanceSpy } = await load();
    initializePerformanceMonitoring();

    emit('resource', [
      { name: '/main.css', requestStart: 0, responseEnd: 20, transferSize: 10 * 1024 },
      { name: '/logo.png', requestStart: 0, responseEnd: 20, transferSize: 0, decodedBodySize: 50 * 1024 },
    ]);

    const budgets = performanceMonitor.getBudgetsStatus();
    expect(budgets.find(b => b.resource === 'total-css-size')?.current).toBe(10);
    expect(budgets.find(b => b.resource === 'total-image-size')?.current).toBe(50);
    expect(performanceSpy).not.toHaveBeenCalledWith(expect.objectContaining({ category: 'resource' }));
    expect(performanceMonitor.isPerformanceGood()).toBe(true);
    cleanupPerformanceMonitoring();
  });

  it('reports clicks and form submits as user interactions', async () => {
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring, interactionSpy } = await load();
    initializePerformanceMonitoring();

    const button = document.createElement('button');
    button.id = 'save';
    button.className = 'primary';
    document.body.appendChild(button);
    button.click();

    const form = document.createElement('form');
    form.id = 'mood';
    document.body.appendChild(form);
    form.dispatchEvent(new Event('submit', { bubbles: true }));

    expect(interactionSpy).toHaveBeenCalledWith('click', expect.any(Number), { element: 'button', className: 'primary', id: 'save' });
    expect(interactionSpy).toHaveBeenCalledWith('form-submit', 0, { formId: 'mood', formClass: '' });

    cleanupPerformanceMonitoring();
    interactionSpy.mockClear();
    button.click();
    expect(interactionSpy).not.toHaveBeenCalled();
    button.remove();
    form.remove();
  });

  it('reports memory usage every 30 seconds and stops after cleanup', async () => {
    vi.useFakeTimers();
    Object.defineProperty(performance, 'memory', {
      configurable: true,
      value: { usedJSHeapSize: 60 * 1024 * 1024, totalJSHeapSize: 0, jsHeapSizeLimit: 0 },
    });
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring, performanceSpy } = await load();
    initializePerformanceMonitoring();

    vi.advanceTimersByTime(30000);
    expect(performanceSpy).toHaveBeenCalledWith({ name: 'Memory Usage', value: 60, unit: 'mb', category: 'memory' });

    cleanupPerformanceMonitoring();
    performanceSpy.mockClear();
    vi.advanceTimersByTime(60000);
    expect(performanceSpy).not.toHaveBeenCalled();
    delete (performance as unknown as { memory?: unknown }).memory;
  });

  it('reports page load and DOM content loaded when the page has already loaded', async () => {
    vi.spyOn(performance, 'getEntriesByType').mockReturnValue([
      { fetchStart: 100, loadEventEnd: 1300, domContentLoadedEventEnd: 700 } as unknown as PerformanceEntry,
    ]);
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring, performanceSpy } = await load();
    initializePerformanceMonitoring();

    expect(performanceSpy).toHaveBeenCalledWith({ name: 'Page Load Time', value: 1200, unit: 'ms', category: 'page-load' });
    expect(performanceSpy).toHaveBeenCalledWith({ name: 'DOM Content Loaded', value: 600, unit: 'ms', category: 'page-load' });
    cleanupPerformanceMonitoring();
  });

  it('disconnects its observers on cleanup', async () => {
    const { initializePerformanceMonitoring, cleanupPerformanceMonitoring } = await load();
    initializePerformanceMonitoring();
    cleanupPerformanceMonitoring();
    expect(disconnects.sort()).toEqual(['navigation', 'resource']);
  });

  it('reports a custom measure and a custom timing', async () => {
    const { performanceMonitor, performanceSpy } = await load();
    vi.spyOn(performance, 'mark').mockImplementation(() => undefined as unknown as PerformanceMark);
    vi.spyOn(performance, 'measure').mockImplementation(() => undefined as unknown as PerformanceMeasure);
    vi.spyOn(performance, 'getEntriesByName').mockReturnValue([{ duration: 42 } as PerformanceEntry]);

    performanceMonitor.mark('start');
    performanceMonitor.mark('end');
    performanceMonitor.measure('save-mood', 'start', 'end');
    performanceMonitor.timing('chat-reply', 250, 'ai');

    expect(performance.mark).toHaveBeenCalledWith('start');
    expect(performanceSpy).toHaveBeenCalledWith({ name: 'save-mood', value: 42, unit: 'ms', category: 'custom' });
    expect(performanceSpy).toHaveBeenCalledWith({ name: 'chat-reply', value: 250, unit: 'ms', category: 'ai' });
  });

  it('does not throw when marks or measures fail', async () => {
    const { performanceMonitor, performanceSpy } = await load();
    vi.spyOn(performance, 'mark').mockImplementation(() => { throw new Error('no mark'); });
    vi.spyOn(performance, 'measure').mockImplementation(() => { throw new Error('no measure'); });

    expect(() => performanceMonitor.mark('x')).not.toThrow();
    expect(() => performanceMonitor.measure('y', 'a', 'b')).not.toThrow();
    expect(performanceSpy).not.toHaveBeenCalled();
  });
});
