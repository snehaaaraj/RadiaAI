import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createReviewSet } from '@/radia_ai/features/jamaRequirementReviewer/api/review';
import { useReviewSetId } from './useReviewSetId';
import type { ReviewSet } from '@/types/api';

vi.mock('@/radia_ai/features/jamaRequirementReviewer/api/review', () => ({
  createReviewSet: vi.fn(),
}));

const createMock = vi.mocked(createReviewSet);

function reviewSet(setId: string): ReviewSet {
  return { set_id: setId, created_at: new Date().toISOString(), requirement_count: 3 };
}

describe('useReviewSetId', () => {
  beforeEach(() => {
    createMock.mockReset();
  });

  it('creates the set once even when several reviews start at the same time', async () => {
    createMock.mockResolvedValue(reviewSet('set-a'));
    const { result } = renderHook(() => useReviewSetId());

    let ids: Array<string | null> = [];
    await act(async () => {
      ids = await Promise.all([
        result.current.ensureSetId('spec.pdf', 3),
        result.current.ensureSetId('spec.pdf', 3),
      ]);
    });

    expect(ids).toEqual(['set-a', 'set-a']);
    expect(createMock).toHaveBeenCalledTimes(1);
    expect(createMock).toHaveBeenCalledWith({ filename: 'spec.pdf', requirement_count: 3 });
    expect(result.current.setId).toBe('set-a');
  });

  it('keeps a restored set id without creating a new one', async () => {
    const { result } = renderHook(() => useReviewSetId('set-restored'));

    let id: string | null = null;
    await act(async () => {
      id = await result.current.ensureSetId('spec.pdf', 3);
    });

    expect(id).toBe('set-restored');
    expect(createMock).not.toHaveBeenCalled();
  });

  it('starts a new set after reset and ignores a creation that finishes afterwards', async () => {
    let resolveCreate: (value: ReviewSet) => void = () => undefined;
    createMock.mockReturnValueOnce(new Promise((resolve) => (resolveCreate = resolve)));
    const { result } = renderHook(() => useReviewSetId());

    let pending: Promise<string | null> = Promise.resolve(null);
    act(() => {
      pending = result.current.ensureSetId('spec.pdf', 3);
    });
    act(() => result.current.reset());
    await act(async () => {
      resolveCreate(reviewSet('set-stale'));
      await pending;
    });

    expect(result.current.setId).toBeNull();

    createMock.mockResolvedValue(reviewSet('set-b'));
    await act(async () => {
      await result.current.ensureSetId('spec.pdf', 3);
    });
    expect(result.current.setId).toBe('set-b');
  });

  it('surfaces a creation failure and resolves null so no review runs', async () => {
    const failure = new Error('network down');
    createMock.mockRejectedValue(failure);
    const { result } = renderHook(() => useReviewSetId());

    let id: string | null = 'unset';
    await act(async () => {
      id = await result.current.ensureSetId('spec.pdf', 3);
    });

    expect(id).toBeNull();
    expect(result.current.error).toBe(failure);
    expect(result.current.isCreating).toBe(false);
  });
});
