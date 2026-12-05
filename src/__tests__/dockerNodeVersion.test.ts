/**
 * Every Dockerfile builds on the Node version CI and Vercel use.
 *
 * Was: Dockerfile (used by docker-compose) was on node:18 while package.json
 * requires Node >= 22 and .nvmrc, CI and Vercel use 22, so the compose build
 * ran on a Node the app does not support.
 * Now: each `FROM node:` line names the major version in .nvmrc.
 */
import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';

const major = readFileSync('.nvmrc', 'utf8').trim().replace(/^v/, '').split('.')[0];
const dockerfiles = readdirSync('.').filter((name) => /^Dockerfile/.test(name));

describe('Dockerfile Node version', () => {
  it.each(dockerfiles)('%s uses the Node major from .nvmrc', (file) => {
    const versions = [...readFileSync(file, 'utf8').matchAll(/^FROM node:(\d+)/gm)].map((m) => m[1]);
    expect(versions.length).toBeGreaterThan(0);
    expect(versions.every((v) => v === major)).toBe(true);
  });
});
