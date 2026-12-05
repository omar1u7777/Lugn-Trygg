/**
 * A saved memory can be deleted from "Mina Minnen".
 *
 * Was: the list had no way to delete a memory, so a recording or photo the
 * person regretted stayed until they deleted their whole account.
 * Now: each memory has a "Ta bort minnet" button. It asks first; on yes the
 * memory is deleted (with its files, on the server) and leaves the list, and
 * a failed delete keeps it there and says so.
 */
import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { vi, describe, test, expect, beforeEach } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import MemoryJournal from '../MemoryJournal';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({ t: (key: string, fallback?: string) => fallback || key, i18n: { language: 'sv' } }),
}));
vi.mock('../../hooks/useAuth', () => ({
  default: () => ({ user: { user_id: 'test-user-123' }, token: 'test-token' }),
}));
vi.mock('../../utils/logger', () => ({
  logger: { debug: () => {}, error: () => {}, warn: () => {}, info: () => {} },
}));

const mockGet = vi.fn();
const mockDelete = vi.fn();
vi.mock('../../api/api', () => ({
  api: {
    post: vi.fn(),
    get: (...args: unknown[]) => mockGet(...args),
    delete: (...args: unknown[]) => mockDelete(...args),
  },
}));

const memory = (id: string, contentPreview: string) => ({
  id, contentPreview, hasAudio: true, photoCount: 1, tags: [], createdAt: '2026-12-05T10:00:00Z',
});

const openList = async () => {
  render(<BrowserRouter><MemoryJournal /></BrowserRouter>);
  fireEvent.click(screen.getByRole('button', { name: /Mina Minnen/ }));
  return screen.findByText('Promenad vid havet');
};

describe('deleting a memory', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGet.mockResolvedValue({ data: { data: { memories: [
      memory('u_20261205100000', 'Promenad vid havet'),
      memory('u_20261204100000', 'Middag med mamma'),
    ] } } });
  });

  test('asks first, then deletes the memory and takes it off the list', async () => {
    mockDelete.mockResolvedValue({ data: { success: true } });
    const item = (await openList()).closest('li') as HTMLElement;

    fireEvent.click(within(item).getByRole('button', { name: 'Ta bort minnet' }));
    expect(mockDelete).not.toHaveBeenCalled();
    fireEvent.click(within(item).getByRole('button', { name: 'Ja, ta bort' }));

    await waitFor(() => expect(screen.queryByText('Promenad vid havet')).toBeNull());
    expect(mockDelete).toHaveBeenCalledWith('/api/v1/memory/list/u_20261205100000');
    expect(screen.getByText('Middag med mamma')).toBeTruthy();
  });

  test('changing your mind keeps the memory', async () => {
    const item = (await openList()).closest('li') as HTMLElement;

    fireEvent.click(within(item).getByRole('button', { name: 'Ta bort minnet' }));
    fireEvent.click(within(item).getByRole('button', { name: 'Avbryt' }));

    expect(mockDelete).not.toHaveBeenCalled();
    expect(screen.getByText('Promenad vid havet')).toBeTruthy();
  });

  test('a failed delete keeps the memory and says so', async () => {
    mockDelete.mockRejectedValue(new Error('network'));
    const item = (await openList()).closest('li') as HTMLElement;

    fireEvent.click(within(item).getByRole('button', { name: 'Ta bort minnet' }));
    fireEvent.click(within(item).getByRole('button', { name: 'Ja, ta bort' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Minnet kunde inte tas bort. Försök igen.');
    expect(screen.getByText('Promenad vid havet')).toBeTruthy();
  });
});
