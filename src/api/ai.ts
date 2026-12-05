import { api, unwrapApiResponse } from "./client";
import { withSignal } from "./requestOptions";
import { ApiError } from "./errors";
import { API_ENDPOINTS } from "./constants";
import { logger } from "../utils/logger";

/**
 * Chat response from AI chatbot (supports both camelCase and snake_case)
 */
export interface ChatResponse {
  success?: boolean;
  data?: {
    response: string;
    emotionsDetected?: string[];
    suggestedActions?: string[];
    exerciseRecommendations?: string[];
    crisisDetected?: boolean;
    crisisAnalysis?: Record<string, unknown>;
    aiGenerated?: boolean;
    modelUsed?: string;
    sentimentAnalysis?: {
      sentiment: 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL';
      emotions: string[];
    };
    aiFeatureSuggestions?: {
      suggestStory: boolean;
      suggestForecast: boolean;
      storyReason: string;
      forecastReason: string;
    };
  };
  // Direct response fields (camelCase)
  response: string;
  emotionsDetected?: string[];
  suggestedActions?: string[];
  exerciseRecommendations?: string[];
  crisisDetected?: boolean;
  crisisAnalysis?: Record<string, unknown>;
  aiGenerated?: boolean;
  modelUsed?: string;
  sentimentAnalysis?: {
    sentiment: 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL';
    emotions: string[];
  };
  aiFeatureSuggestions?: {
    suggestStory: boolean;
    suggestForecast: boolean;
    storyReason: string;
    forecastReason: string;
  };
  // Legacy snake_case fields for backward compatibility
  /** @deprecated Use response instead */
  message?: string;
  emotions_detected?: string[];
  /** Alias for emotions_detected for backward compatibility */
  emotions?: string[];
  suggested_actions?: string[];
  exercise_recommendations?: string[];
  crisis_detected?: boolean;
  crisis_analysis?: Record<string, unknown>;
  ai_generated?: boolean;
  model_used?: string;
  sentiment_analysis?: {
    sentiment: 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL';
    emotions: string[];
  };
  /** Shorthand for sentiment_analysis.sentiment */
  sentiment?: 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL';
  ai_feature_suggestions?: {
    suggest_story: boolean;
    suggest_forecast: boolean;
    story_reason: string;
    forecast_reason: string;
  };
}

/**
 * Chat history message (supports both camelCase and snake_case)
 */
export interface ChatHistoryMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  // camelCase fields
  emotionsDetected?: string[];
  suggestedActions?: string[];
  crisisDetected?: boolean;
  crisisAnalysis?: Record<string, unknown>;
  aiGenerated?: boolean;
  modelUsed?: string;
  // Legacy snake_case fields
  emotions_detected?: string[];
  suggested_actions?: string[];
  crisis_detected?: boolean;
  crisis_analysis?: Record<string, unknown>;
  ai_generated?: boolean;
  model_used?: string;
}

/**
 * Exercise session content (supports both camelCase and snake_case)
 */
export interface ExerciseContent {
  title: string;
  description: string;
  // camelCase
  durationMinutes?: number;
  // Legacy snake_case
  duration_minutes?: number;
  steps: string[];
  tips: string;
  benefits: string;
  instructions: string;
}

export interface ExerciseSession {
  success?: boolean;
  data?: {
    exercise: ExerciseContent;
    exerciseType: string;
    duration: number;
    startedAt: string;
  };
  exercise: ExerciseContent;
  // camelCase
  exerciseType?: string;
  startedAt?: string;
  // Legacy snake_case
  exercise_type?: string;
  started_at?: string;
  duration: number;
}

/**
 * AI-generated therapeutic story exposed to the UI.
 */
export interface AIStory {
  id: string;
  title: string;
  content: string;
  mood: string;
  category: string;
  duration: number; // seconds
  isFavorite: boolean;
  createdAt: string;
}

/**
 * Raw story item returned by GET /api/v1/ai/stories.
 */
interface StoryHistoryItem {
  id: string;
  title?: string;
  durationMinutes?: number;
  storyPreview?: string;
  dominantMood?: string;
  locale?: string;
  moodDataPoints?: number;
  aiGenerated?: boolean;
  modelUsed?: string;
  confidence?: number;
  generatedAt?: string;
}

/**
 * Raw response returned by POST /api/v1/ai/story.
 */
interface GeneratedStoryResponse {
  id?: string | null;
  /** False when the AI service failed and a general story was returned unsaved. */
  saved?: boolean;
  title?: string;
  durationMinutes?: number;
  story?: string;
  dominantMood?: string;
  locale?: string;
  moodSummary?: Record<string, unknown>;
  aiGenerated?: boolean;
  modelUsed?: string;
  confidence?: number;
  wordCount?: number;
  generatedAt?: string;
}

const WORDS_PER_MINUTE = 130;

const estimateDurationSeconds = (text: string): number => {
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(60, Math.ceil((words / WORDS_PER_MINUTE) * 60));
};

const TITLE_MAX_LENGTH = 60;

/**
 * A card title for a story that has none of its own.
 *
 * Stories often open with a markdown heading ("### Vandraren och den stilla
 * sjön"), which is the real title; otherwise the first sentence stands in.
 * The old version took the first 60 characters of the raw text, so titles
 * carried the "###" and stopped mid-word ("…bodde i en lit").
 */
export const deriveTitle = (text: string): string => {
  if (!text) return "Berättelse utan titel";
  const firstLine = text.trim().split("\n")[0] ?? "";
  const heading = /^#{1,6}\s+(.+)$/.exec(firstLine.trim());
  const source = heading?.[1] ?? (text.trim().split(/[.!?]\s+/)[0] ?? "");
  const clean = source.replace(/[#*_`]/g, "").replace(/\s+/g, " ").trim().replace(/[.!?]+$/, "");
  if (!clean) return "Berättelse utan titel";
  if (clean.length <= TITLE_MAX_LENGTH) return clean;
  const cut = clean.slice(0, TITLE_MAX_LENGTH);
  const lastSpace = cut.lastIndexOf(" ");
  return `${(lastSpace > 0 ? cut.slice(0, lastSpace) : cut).trimEnd()}…`;
};

const normaliseMood = (mood: unknown): string =>
  typeof mood === "string" && mood ? mood.toLowerCase() : "neutral";

const MOOD_LABELS: Record<string, string> = {
  happy: "Glad",
  calm: "Lugn",
  neutral: "Neutral",
  sad: "Ledsen",
  anxious: "Orolig",
  stressed: "Stressad",
};

/** The story's mood in Swedish; the backend sends an English id. */
export const moodLabel = (mood: string): string => MOOD_LABELS[mood] ?? "Neutral";

/** Text without markdown marks, whitespace collapsed. */
const plainText = (text: string): string =>
  text
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/[*_`#]/g, "")
    .replace(/\s+/g, " ")
    .trim();

/** A card's excerpt: plain text, cut at a word. */
export const storyExcerpt = (text: string, maxLength: number): string => {
  const plain = plainText(text);
  if (plain.length <= maxLength) return plain;
  const cut = plain.slice(0, maxLength);
  const lastSpace = cut.lastIndexOf(" ");
  return `${(lastSpace > 0 ? cut.slice(0, lastSpace) : cut).trimEnd()}…`;
};

/**
 * The title and the text to show. The server's title is used when it sends
 * one. Otherwise the title is guessed from a heading line, and that line is
 * taken out of the text so the card does not open with its own title twice.
 */
const titleAndBody = (title: unknown, content: string): { title: string; body: string } => {
  const body = content.trim();
  if (typeof title === "string" && title.trim()) return { title: plainText(title), body };
  const [firstLine = "", ...rest] = body.split("\n");
  if (/^#{1,6}\s+/.test(firstLine.trim())) {
    return { title: deriveTitle(firstLine), body: rest.join("\n").trim() };
  }
  return { title: deriveTitle(body), body };
};

const durationSeconds = (minutes: unknown, text: string): number =>
  typeof minutes === "number" && Number.isFinite(minutes) && minutes > 0
    ? Math.round(minutes * 60)
    : estimateDurationSeconds(text);

const deriveMood = (raw: { dominantMood?: string; moodSummary?: Record<string, unknown> }): string =>
  normaliseMood(raw.dominantMood ?? raw.moodSummary?.dominant_mood ?? raw.moodSummary?.dominantMood);

const mapHistoryToAIStory = (raw: StoryHistoryItem): AIStory => {
  const { title, body } = titleAndBody(raw.title, raw.storyPreview || "");
  const mood = normaliseMood(raw.dominantMood);
  return {
    id: raw.id,
    title,
    content: body,
    mood,
    category: moodLabel(mood),
    duration: durationSeconds(raw.durationMinutes, body),
    isFavorite: false,
    createdAt: raw.generatedAt || "",
  };
};

const mapGeneratedToAIStory = (raw: GeneratedStoryResponse): AIStory => {
  const { title, body } = titleAndBody(raw.title, raw.story || "");
  const mood = deriveMood(raw);
  return {
    // Prefer the server's real doc id. The old `generated-${Date.now()}`
    // fallback silently broke favourites: a story favourited right after
    // generation was keyed to an id the history endpoint never returns, so
    // the favourite vanished on reload and left an orphaned entry in
    // localStorage forever.
    id: raw.id || `generated-${Date.now()}`,
    title,
    content: body,
    mood,
    category: moodLabel(mood),
    duration: durationSeconds(raw.durationMinutes, body),
    isFavorite: false,
    createdAt: raw.generatedAt || new Date().toISOString(),
  };
};

/**
 * Pattern analysis response (supports both camelCase and snake_case)
 */
export interface PatternAnalysisResponse {
  success?: boolean;
  data?: {
    patternAnalysis: {
      pattern_analysis: string;
      predictions: string;
      confidence: number;
    };
    dataPointsAnalyzed: number;
    analysisTimestamp: string;
  };
  // camelCase fields
  patternAnalysis?: {
    pattern_analysis: string;
    predictions: string;
    confidence: number;
  };
  dataPointsAnalyzed?: number;
  analysisTimestamp?: string;
  // Legacy snake_case fields
  pattern_analysis?: {
    pattern_analysis: string;
    predictions: string;
    confidence: number;
  };
  data_points_analyzed?: number;
  analysis_timestamp?: string;
}

/**
 * Chat with AI therapeutic assistant
 * @param userId - User ID (for backward compatibility, now extracted from JWT)
 * @param message - User message
 * @returns Promise resolving to AI response
 * @throws Error if chat fails
 */
export const chatWithAI = async (
  userId: string,
  message: string,
  signal?: AbortSignal
): Promise<ChatResponse> => {
  try {
    const response = await api.post<ChatResponse>(API_ENDPOINTS.CHATBOT.CHAT, {
      user_id: userId,
      message,
    }, {
      timeout: 60000, // 60 second timeout for AI chat (longer than default 15s)
      ...withSignal(signal),
    });
    // Handle both APIResponse (data wrapper) and direct format
    const raw = response.data as unknown as Record<string, unknown>;
    const data: Record<string, unknown> = (raw.data as Record<string, unknown>) || raw;
    return {
      response: (data.response as string) || '',
      emotionsDetected: (data.emotionsDetected || data.emotions_detected || []) as string[],
      suggestedActions: (data.suggestedActions || data.suggested_actions || []) as string[],
      crisisDetected: data.crisisDetected ?? data.crisis_detected ?? false,
      aiGenerated: data.aiGenerated ?? data.ai_generated ?? true,
      modelUsed: data.modelUsed || data.model_used || 'unknown',
    };
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw ApiError.fromAxiosError(error);
  }
};

/**
 * Get chat history for user
 * @param userId - User ID (optional, extracted from JWT on backend)
 * @returns Promise resolving to chat history messages
 * @throws Error if history retrieval fails
 */
export const getChatHistory = async (
  _userId?: string
): Promise<{ conversation: ChatHistoryMessage[] }> => {
  try {
    const response = await api.get<{ data?: { conversation: ChatHistoryMessage[] }; conversation?: ChatHistoryMessage[] }>(
      API_ENDPOINTS.CHATBOT.CHAT_HISTORY
    );
    // Handle both APIResponse (data wrapper) and direct format
    const conversation = response.data.data?.conversation || response.data.conversation || [];
    return { conversation };
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw ApiError.fromAxiosError(error);
  }
};

/**
 * Notify the backend that a chat session has ended.
 *
 * Triggers background generation of a structured session summary that the AI
 * uses as long-term memory in future sessions. Best-effort: never throws to
 * the caller — failing to summarise must not block UX.
 */
export const closeChatSession = async (): Promise<void> => {
  try {
    await api.post(API_ENDPOINTS.CHATBOT.SESSION_CLOSE);
  } catch (error) {
    // Intentionally swallowed — summary is non-critical for the user.
    // Errors are still captured in the api client's logger.
  }
};

/**
 * Analyze mood patterns for user
 * @returns Promise resolving to pattern analysis
 * @throws Error if analysis fails
 */
export const analyzeMoodPatterns = async (): Promise<PatternAnalysisResponse> => {
  try {
    const response = await api.post<PatternAnalysisResponse>(
      API_ENDPOINTS.CHATBOT.ANALYZE_PATTERNS
    );
    // Handle both APIResponse (data wrapper) and direct format
    const raw = response.data as unknown as Record<string, unknown>;
    const data: Record<string, unknown> = (raw.data as Record<string, unknown>) || raw;
    return {
      patternAnalysis: (data.patternAnalysis || data.pattern_analysis) as string,
      dataPointsAnalyzed: (data.dataPointsAnalyzed ?? data.data_points_analyzed ?? 0) as number,
      analysisTimestamp: (data.analysisTimestamp || data.analysis_timestamp || '') as string,
    };
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw ApiError.fromAxiosError(error);
  }
};

/**
 * Start an exercise session
 * @param exerciseType - Type of exercise: 'breathing' | 'mindfulness' | 'cbt_thought_record' | 'gratitude' | 'progressive_relaxation'
 * @param duration - Duration in minutes (1-60)
 * @returns Promise resolving to exercise session
 * @throws Error if exercise start fails
 */
export const startExercise = async (
  exerciseType: 'breathing' | 'mindfulness' | 'cbt_thought_record' | 'gratitude' | 'progressive_relaxation',
  duration: number = 5
): Promise<ExerciseSession> => {
  try {
    const response = await api.post<ExerciseSession>(API_ENDPOINTS.CHATBOT.EXERCISE, {
      exerciseType,  // Send camelCase (backend accepts both)
      duration,
    });
    // Handle both APIResponse (data wrapper) and direct format
    const raw = response.data as unknown as Record<string, unknown>;
    const data: Record<string, unknown> = (raw.data as Record<string, unknown>) || raw;
    return {
      exercise: data.exercise as string,
      exerciseType: (data.exerciseType || data.exercise_type) as string,
      startedAt: (data.startedAt || data.started_at) as string,
      duration: data.duration as number,
    };
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw ApiError.fromAxiosError(error);
  }
};

/**
 * Mark an exercise as completed
 * @param userId - User ID
 * @param exerciseId - Exercise ID
 * @returns Promise resolving to completion response
 * @throws Error if completion fails
 */
export const completeExercise = async (
  userId: string,
  exerciseId: string
): Promise<{ message: string }> => {
  try {
    const response = await api.post<{ message: string }>(
      `${API_ENDPOINTS.CHATBOT.EXERCISE_COMPLETE}/${userId}/${exerciseId}/complete`
    );
    return response.data;
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw ApiError.fromAxiosError(error);
  }
};

/**
 * Transcribe audio to text
 * @param audioBlob - Audio blob to transcribe
 * @returns Promise resolving to transcription result
 * @note This endpoint may require additional backend implementation
 */
export const transcribeAudio = async (
  audioBlob: Blob
): Promise<{ text: string; confidence: number }> => {
  try {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.webm');

    const response = await api.post<{ text: string; confidence: number }>(
      API_ENDPOINTS.VOICE.TRANSCRIBE_AUDIO,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );
    return response.data;
  } catch (error: unknown) {
    // Fallback for unimplemented endpoint
    logger.warn('Audio transcription not available, using fallback');
    return { text: '', confidence: 0 };
  }
};

/**
 * Analyze voice emotion from audio
 * @param audioBlob - Audio blob to analyze
 * @returns Promise resolving to emotion analysis
 * @note This endpoint may require additional backend implementation
 */
export const analyzeVoiceEmotion = async (
  audioBlob: Blob
): Promise<{ emotion: string; confidence: number }> => {
  try {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.webm');

    const response = await api.post<{ emotion: string; confidence: number }>(
      API_ENDPOINTS.VOICE.ANALYZE_VOICE_EMOTION,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );
    return response.data;
  } catch (error: unknown) {
    // Fallback for unimplemented endpoint
    logger.warn('Voice emotion analysis not available, using fallback');
    return { emotion: 'neutral', confidence: 0.5 };
  }
};

/**
 * Fetch the user's generated therapeutic story history.
 * @returns Promise resolving to normalized AIStory array
 * @throws Error if retrieval fails
 */
export const getStories = async (): Promise<AIStory[]> => {
  try {
    const response = await api.get<{ stories?: StoryHistoryItem[] }>(
      API_ENDPOINTS.AI.GET_STORIES
    );
    const payload = unwrapApiResponse(response.data);
    const rawStories = payload?.stories || [];
    return rawStories.map(mapHistoryToAIStory);
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw ApiError.fromAxiosError(error);
  }
};

/**
 * Generate a new personalized therapeutic story.
 * @param locale - Preferred locale (sv/en/no)
 * @returns Promise resolving to normalized AIStory
 * @throws Error if generation fails
 */
export const generateStory = async (locale: string): Promise<AIStory> => {
  try {
    const response = await api.post<GeneratedStoryResponse>(
      API_ENDPOINTS.AI.GENERATE_STORY,
      { locale },
      { timeout: 120000 } // AI generation can exceed the default 15s timeout
    );
    const payload = unwrapApiResponse(response.data);
    return mapGeneratedToAIStory(payload);
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw ApiError.fromAxiosError(error);
  }
};