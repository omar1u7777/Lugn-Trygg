/**
 * A simulated health sync, for a server that has no OAuth credentials.
 *
 * Without credentials a provider cannot be connected, and the page showed the
 * server's sentence about a .env file. Someone trying the app instead sees
 * what a sync looks like: seven days of sample steps and sleep, built here,
 * clearly labelled, and never sent anywhere or stored.
 */
import { ApiError } from '../../api/errors';

export interface DemoHealthDay {
  date: string;
  steps: number;
  sleepHours: number;
}

/** True for the server's answer that a provider has no OAuth credentials. */
export const isOAuthNotConfigured = (error: unknown): boolean => {
  if (!(error instanceof ApiError)) return false;
  const code = (error.data as { error?: unknown } | undefined)?.error;
  return code === 'OAUTH_NOT_CONFIGURED';
};

/** Seven days ending yesterday; the same numbers every time for the same day. */
export const buildDemoHealthData = (now: Date = new Date()): DemoHealthDay[] =>
  Array.from({ length: 7 }, (_, index) => {
    const day = new Date(now);
    day.setDate(now.getDate() - (7 - index));
    const seed = (day.getDate() * 37 + day.getMonth() * 11) % 100;
    return {
      date: day.toISOString().slice(0, 10),
      steps: 5200 + seed * 55,
      sleepHours: Math.round((6.2 + (seed % 20) / 10) * 10) / 10,
    };
  });

export const summarizeDemo = (days: DemoHealthDay[]) => {
  const steps = Math.round(days.reduce((sum, d) => sum + d.steps, 0) / days.length);
  const sleep = Math.round((days.reduce((sum, d) => sum + d.sleepHours, 0) / days.length) * 10) / 10;
  return { steps, sleep };
};
