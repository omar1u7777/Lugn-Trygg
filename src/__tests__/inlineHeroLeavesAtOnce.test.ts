/**
 * The splash hero leaves the accessibility tree as soon as the app takes over.
 *
 * Was: index.html shows a static hero with its own <h1> while the app loads.
 * Once the app had rendered its page, public/initial-loader.js faded the hero
 * out over 360 ms and only then removed it, so for that time the page had two
 * <h1> headings and screen readers had both. The e2e test that reloads the
 * dashboard saw both now and then ("strict mode violation: heading level 1
 * resolved to 2 elements").
 * Now: the hero is hidden from assistive technology (aria-hidden, inert) the
 * moment its removal starts; it still fades out and is removed as before.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

const LOADER = readFileSync(resolve(__dirname, '../../public/initial-loader.js'), 'utf8');

describe('the splash hero', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    document.body.innerHTML = '<section id="inline-hero" class="inline-hero"><h1>Hitta lugn</h1></section>';
    (window as Window & { __tailwindReady?: boolean }).__tailwindReady = true;
    // The loader is a classic script; run it the way the page does.
    new Function(LOADER)();
  });

  afterEach(() => {
    vi.useRealTimers();
    document.body.innerHTML = '';
  });

  it('is hidden from assistive technology when its removal starts, before it has faded', () => {
    const hero = document.getElementById('inline-hero') as HTMLElement;

    window.__removeInlineHero?.();

    expect(hero.getAttribute('aria-hidden')).toBe('true');
    expect(hero.hasAttribute('inert')).toBe(true);
    expect(document.getElementById('inline-hero')).not.toBeNull();
  });

  it('is still removed once it has faded', () => {
    window.__removeInlineHero?.();
    vi.advanceTimersByTime(400);

    expect(document.getElementById('inline-hero')).toBeNull();
  });
});
