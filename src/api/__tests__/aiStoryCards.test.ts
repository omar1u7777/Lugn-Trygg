/**
 * Story cards have a clean title of their own, a plain excerpt and a Swedish mood.
 *
 * The title was guessed from the story text: a "### Rubrik" line, or else the
 * whole first sentence, which then opened the excerpt as well. The excerpt
 * showed the raw "**" and "###", and the mood badge the backend's English id
 * ("happy", "neutral"). The server now sends a title; without one the guess
 * is kept but not repeated in the text.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('../client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../client')>();
  return { ...actual, api: { get: vi.fn(), post: vi.fn() } };
});
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));

import { api } from '../client';
import { generateStory, getStories, storyExcerpt, moodLabel } from '../ai';

const generated = (data: Record<string, unknown>) =>
  vi.mocked(api.post).mockResolvedValue({ data: { success: true, data: { id: 's1', ...data } } } as never);

describe('story cards', () => {
  beforeEach(() => vi.clearAllMocks());

  it('use the title the server sends, and its length', async () => {
    generated({ title: 'Fyren i dimman', story: 'Det var en gång en fyr.', durationMinutes: 4, dominantMood: 'calm' });

    const story = await generateStory('sv');

    expect(story.title).toBe('Fyren i dimman');
    expect(story.duration).toBe(240);
    expect(story.category).toBe('Lugn');
  });

  it('do not repeat a guessed title as the first line of the text', async () => {
    generated({ story: '### Vandraren\n\nVandraren gick genom skogen.' });

    const story = await generateStory('sv');

    expect(story.title).toBe('Vandraren');
    expect(story.content.startsWith('Vandraren gick')).toBe(true);
  });

  it('read the title from the history as well', async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { success: true, data: { stories: [
      { id: 'h1', title: 'Stigen', storyPreview: '**Stigen** ledde uppåt.', dominantMood: 'happy' },
    ] } } } as never);

    const [story] = await getStories();

    expect(story?.title).toBe('Stigen');
    expect(story?.category).toBe('Glad');
  });

  it('show an excerpt without markdown', () => {
    expect(storyExcerpt('## Rubrik\n\n**Fet** och *kursiv* text, med `kod`.', 150)).toBe('Rubrik Fet och kursiv text, med kod.');
  });

  it('cut a long excerpt at a word', () => {
    expect(storyExcerpt('ett två tre fyra fem', 9)).toBe('ett två…');
  });

  it.each([['happy', 'Glad'], ['neutral', 'Neutral'], ['calm', 'Lugn'], ['sad', 'Ledsen'], ['anxious', 'Orolig'], ['okänd', 'Neutral']])(
    'say %s in Swedish', (mood, label) => {
      expect(moodLabel(mood)).toBe(label);
    },
  );
});
