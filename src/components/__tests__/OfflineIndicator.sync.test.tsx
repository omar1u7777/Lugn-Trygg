/**
 * Coming back online marks nothing as synced that was never sent.
 *
 * The indicator's "sync" walked the locally stored moods and memories and
 * marked each as synced. It sent none of them: anything stored there would
 * have been counted as saved and never uploaded.
 */
import React from 'react';
import { render, waitFor } from '@testing-library/react';
import { vi, describe, it, expect } from 'vitest';

const storage = vi.hoisted(() => ({
  getUnsyncedData: vi.fn(() => ({
    moods: [{ id: 'm1', mood: 'Glad', intensity: 7, timestamp: 1, synced: false }],
    memories: [{ id: 'x1', title: 't', content: 'c', timestamp: 1, synced: false }],
    requests: [],
  })),
  markMoodAsSynced: vi.fn(),
  markMemoryAsSynced: vi.fn(),
  listenForOnlineStatus: vi.fn((online: () => void) => { online(); return () => {}; }),
}));

vi.mock('../../services/offlineStorage', () => ({ default: storage, ...storage }));
vi.mock('../../utils/logger', () => ({ logger: { debug: vi.fn(), warn: vi.fn(), error: vi.fn(), info: vi.fn() } }));

import { OfflineIndicator } from '../OfflineIndicator';

describe('OfflineIndicator', () => {
  it('does not mark unsent moods or memories as synced', async () => {
    render(<OfflineIndicator />);

    await waitFor(() => expect(storage.getUnsyncedData).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));

    expect(storage.markMoodAsSynced).not.toHaveBeenCalled();
    expect(storage.markMemoryAsSynced).not.toHaveBeenCalled();
  });
});
