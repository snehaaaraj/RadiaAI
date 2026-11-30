import { describe, expect, it } from 'vitest';
import type { ReviewHistoryEntry } from '@/types/api';
import { pickRecoveredEntry, type AwaitedSetReview } from './useSetReviewRecovery';

const STARTED = Date.parse('2026-01-01T10:00:00Z');

const entry = (overrides: Partial<ReviewHistoryEntry>): ReviewHistoryEntry =>
  ({
    review_id: 'rev-1',
    subject_id: 'WR-ACR-001',
    created_at: '2026-01-01T10:01:00Z',
    requirement_text: 'The aircraft shall fly.',
    completion: { status: 'complete', reason: null, message: '' },
    ...overrides,
  }) as ReviewHistoryEntry;

const item: AwaitedSetReview = {
  key: '0:WR-ACR-001',
  requirementId: 'WR-ACR-001',
  text: 'The aircraft shall fly.',
  startedAt: STARTED,
};

describe('pickRecoveredEntry', () => {
  it('matches the same text when a requirement ID repeats across sections', () => {
    const other = entry({ review_id: 'rev-other', requirement_text: 'The aircraft shall land.' });
    const same = entry({ review_id: 'rev-same', created_at: '2026-01-01T10:00:30Z' });
    expect(pickRecoveredEntry(item, [other, same], new Set(), false)?.review_id).toBe('rev-same');
    expect(pickRecoveredEntry(item, [other, same], new Set(['rev-same']), false)?.review_id).toBe('rev-other');
  });

  it('ignores reviews recorded before the item started', () => {
    expect(pickRecoveredEntry(item, [entry({ created_at: '2026-01-01T09:50:00Z' })], new Set(), false)).toBeNull();
  });

  it('waits for the retry after a failed attempt, and accepts the failure only once expired', () => {
    const failed = entry({ completion: { status: 'failed', reason: 'review_engine_unavailable', message: '' } });
    expect(pickRecoveredEntry(item, [failed], new Set(), false)).toBeNull();
    expect(pickRecoveredEntry(item, [failed], new Set(), true)?.review_id).toBe('rev-1');
  });
});
