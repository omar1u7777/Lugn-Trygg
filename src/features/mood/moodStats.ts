/**
 * Mood statistics by one rule, used by every view that shows them.
 *
 * The same rule as Backend/src/utils/mood_stats.py; both are tested against
 * shared/mood_stats_cases.json. A score is on 1-10. Entries written before
 * the score was the person's own value stored the sentiment scale (-1..1), or
 * 0 with the sentiment beside it: those are converted, not read as 0. Reading
 * them as 0 is what made the same logs average 5.0 on one page and 3.2 on
 * another. Days are Swedish days.
 */

export interface MoodStats {
  /** Every log, scored or not. */
  total: number;
  /** Logs with something to score. */
  scored: number;
  /** Mean score on 1-10, one decimal; null without a scored log. */
  average: number | null;
  /** Share of scored logs at 7/10 or above, in whole percent. */
  positivePercentage: number | null;
  /** Consecutive days with a log, ending today, or yesterday if not yet today. */
  streak: number;
}

type MoodLike = Record<string, unknown>;

export const POSITIVE_FROM = 7;
const TIME_ZONE = 'Europe/Stockholm';

const LABEL_SCORES: ReadonlyArray<readonly [readonly string[], number]> = [
  [['fantastisk', 'underbar', 'lycklig', 'euforisk', 'strålande'], 9],
  [['glad', 'nöjd', 'bra', 'positiv', 'energisk', 'spännande'], 8],
  [['okej', 'lugn', 'avslappnad', 'stabil'], 7],
  [['neutral', 'så där', 'varken', 'medel'], 5],
  [['trött', 'uttråkad', 'irriterad', 'stressad'], 4],
  [['ledsen', 'orolig', 'nervös', 'ängslig'], 3],
  [['arg', 'frustrerad', 'deprimerad', 'hopplös'], 2],
];

const toNumber = (value: unknown): number | null => {
  if (typeof value === 'boolean' || value === null || value === undefined || value === '') return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
};

/** Round halves up; Python's round() is made to do the same on the backend. */
const roundTo = (value: number, places: number): number => {
  const factor = 10 ** places;
  return Math.round(Number((value * factor).toPrecision(12))) / factor;
};

const fromSentiment = (value: number): number => roundTo((value + 1) * 4.5 + 1, 1);

const scoreFromLabel = (label: unknown): number => {
  const text = typeof label === 'string' ? label.toLowerCase() : '';
  for (const [words, score] of LABEL_SCORES) {
    if (words.some((word) => text.includes(word))) return score;
  }
  return 5;
};

/** The entry's mood on 1-10, or null when it has nothing to score. */
export const normalizedScore = (entry: MoodLike): number | null => {
  const score = toNumber(entry.score);
  const sentiment = toNumber(entry.sentiment_score);
  let result: number | null = null;
  if (score !== null) {
    if (score >= 1 && score <= 10) result = score;
    else if (score === 0) {
      result = sentiment !== null && sentiment >= -1 && sentiment <= 1
        ? fromSentiment(sentiment)
        : scoreFromLabel(entry.mood_text);
    } else if (score >= -1 && score <= 1) result = fromSentiment(score);
  }
  if (result === null && sentiment !== null && sentiment >= -1 && sentiment <= 1) {
    result = fromSentiment(sentiment);
  }
  return result === null ? null : Math.min(10, Math.max(1, result));
};

const parseTime = (timestamp: unknown): Date | null => {
  if (timestamp instanceof Date) return Number.isNaN(timestamp.getTime()) ? null : timestamp;
  if (typeof timestamp !== 'string' || !timestamp.trim()) return null;
  const date = new Date(timestamp);
  return Number.isNaN(date.getTime()) ? null : date;
};

const dayParts = new Intl.DateTimeFormat('sv-SE', {
  timeZone: TIME_ZONE, year: 'numeric', month: '2-digit', day: '2-digit',
});
const timeParts = new Intl.DateTimeFormat('sv-SE', {
  timeZone: TIME_ZONE, hour: '2-digit', minute: '2-digit', hour12: false,
});

/** The Swedish calendar day of a moment, as YYYY-MM-DD. */
export const swedishDay = (date: Date): string => dayParts.format(date);

const previousDay = (day: string): string => {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() - 1);
  return date.toISOString().slice(0, 10);
};

export const calculateMoodStats = (logs: ReadonlyArray<MoodLike>, now: Date = new Date()): MoodStats => {
  const scores = logs.map(normalizedScore).filter((score): score is number => score !== null);
  const days = new Set(
    logs.map((log) => parseTime(log.timestamp)).filter((d): d is Date => d !== null).map(swedishDay),
  );

  const today = swedishDay(now);
  let day = days.has(today) ? today : previousDay(today);
  let streak = 0;
  while (days.has(day)) {
    streak += 1;
    day = previousDay(day);
  }

  return {
    total: logs.length,
    scored: scores.length,
    average: scores.length ? roundTo(scores.reduce((sum, s) => sum + s, 0) / scores.length, 1) : null,
    positivePercentage: scores.length
      ? roundTo((100 * scores.filter((s) => s >= POSITIVE_FROM).length) / scores.length, 0)
      : null,
    streak,
  };
};

/** "YYYY-MM-DD · HH:mm" in Swedish time, the same on every mood card. */
export const formatMoodTimestamp = (timestamp: unknown): string => {
  const date = parseTime(timestamp);
  if (!date) return 'Okänd tid';
  return `${swedishDay(date)} · ${timeParts.format(date)}`;
};
