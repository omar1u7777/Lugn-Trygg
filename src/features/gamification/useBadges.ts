import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { getAllMoods, getUserRewards, getAchievements, type Achievement, type UserReward } from '../../api/api';
import { getJournalEntries } from '../../api/journaling';
import useAuth from '../../hooks/useAuth';
import { logger } from '../../utils/logger';
import { calculateMoodStats, swedishDay } from '../mood/moodStats';

export type BadgeRarity = 'common' | 'rare' | 'epic' | 'legendary';

export interface Badge {
  id: string;
  title: string;
  description: string;
  icon: string;
  earned: boolean;
  /** The number the description refers to ({count} or {days}). */
  value: number;
  category: string;
  rarity: BadgeRarity;
  progress?: number;
  maxProgress?: number;
}

export const RARITY_LABELS: Record<BadgeRarity, string> = {
  common: 'Vanlig',
  rare: 'Sällsynt',
  epic: 'Episk',
  legendary: 'Legendarisk',
};

type AuthUserLike = { user_id?: string; uid?: string; id?: string };
type MoodLike = Record<string, unknown>;

/** The longest run of consecutive Swedish days with a log. */
export const longestStreak = (moods: ReadonlyArray<MoodLike>): number => {
  const days = Array.from(new Set(
    moods
      .map((m) => new Date(String(m.timestamp ?? '')))
      .filter((d) => !Number.isNaN(d.getTime()))
      .map(swedishDay),
  )).sort();
  let longest = 0;
  let run = 0;
  let previous: number | null = null;
  for (const day of days) {
    const time = Date.parse(`${day}T12:00:00Z`);
    run = previous !== null && time - previous === 86_400_000 ? run + 1 : 1;
    longest = Math.max(longest, run);
    previous = time;
  }
  return longest;
};

export interface BadgeInput {
  achievements: Achievement[];
  earnedIds: ReadonlySet<string>;
  moods: ReadonlyArray<MoodLike>;
  journalCount: number;
  t: (key: string, fallback: string) => string;
}

/**
 * Every badge and whether it is earned, from the person's real activity.
 * Both the badge page and the rewards header count from this list, so the
 * two can no longer show different numbers.
 */
export const buildBadges = ({ achievements, earnedIds, moods, journalCount, t }: BadgeInput): Badge[] => {
  const stats = calculateMoodStats(moods);
  const longest = longestStreak(moods);
  const progressByType: Record<string, number> = {
    mood_count: stats.total,
    streak: stats.streak,
    // Was hardcoded to 0: "Dagboksdebut" read 0/1 with ten entries.
    journal_count: journalCount,
    referral_count: 0,
    meditation_count: 0,
  };

  const fromAchievements: Badge[] = achievements.map((achievement) => {
    const conditionType = achievement.condition?.type || 'mood_count';
    const conditionValue = achievement.condition?.value || 1;
    const currentValue = progressByType[conditionType] || 0;
    const earned = earnedIds.has(achievement.id) || currentValue >= conditionValue;
    return {
      id: achievement.id,
      // By id: the server's own names are English ("First Step").
      title: t(`achievements.${achievement.id}.title`, achievement.title),
      description: t(`achievements.${achievement.id}.description`, achievement.description),
      icon: earned ? '🏆' : '🔒',
      earned,
      value: currentValue,
      category: conditionType,
      rarity: conditionValue >= 30 ? 'epic' : conditionValue >= 7 ? 'rare' : 'common',
      progress: Math.min(currentValue, conditionValue),
      maxProgress: conditionValue,
    };
  });

  return [
    ...fromAchievements,
    {
      id: 'consistency',
      title: t('badges.consistency.title', 'Konsekvensens mästare'),
      description: t('badges.consistency.desc', 'Längsta svit: {days} dagar'),
      icon: '⭐',
      earned: longest >= 14,
      value: longest,
      category: 'consistency',
      rarity: 'rare',
      progress: Math.min(longest, 14),
      maxProgress: 14,
    },
    {
      id: 'explorer',
      title: t('badges.explorer.title', 'Humörutforskare'),
      description: t('badges.explorer.desc', 'Loggat {count} humör'),
      icon: '🗺️',
      earned: stats.total >= 50,
      value: stats.total,
      category: 'exploration',
      rarity: 'rare',
      progress: Math.min(stats.total, 50),
      maxProgress: 50,
    },
  ];
};

export const unlockedCount = (badges: ReadonlyArray<Badge>): number => badges.filter((b) => b.earned).length;

/** The signed-in person's badges and reward profile. */
export const useBadges = () => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const authUser = (user ?? {}) as AuthUserLike;
  const userId = authUser.user_id || authUser.uid || authUser.id || '';
  const [badges, setBadges] = useState<Badge[]>([]);
  const [rewardProfile, setRewardProfile] = useState<UserReward | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      if (!userId) {
        setBadges([]);
        setRewardProfile(null);
        setLoading(false);
        return;
      }
      try {
        const [moods, rewards, achievements, journal] = await Promise.all([
          // Every entry, not the first page of 50: Mood Warrior needs 100.
          getAllMoods(userId),
          getUserRewards(),
          getAchievements(),
          getJournalEntries(userId, 100).catch((error: unknown) => {
            logger.error('Failed to fetch journal entries for badges', error);
            return [];
          }),
        ]);
        if (cancelled) return;
        setRewardProfile(rewards);
        setBadges(buildBadges({
          achievements: achievements as Achievement[],
          earnedIds: new Set(rewards?.achievements || []),
          moods: moods as MoodLike[],
          journalCount: journal.length,
          t: (key, fallback) => t(key, fallback),
        }));
      } catch (error) {
        logger.error('Failed to calculate badges:', error);
        if (!cancelled) setBadges([]);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => { cancelled = true; };
  }, [userId, t]);

  return { badges, rewardProfile, loading };
};
