import { useCallback, useEffect, useRef, useState } from 'react';
import {
  REQUIREMENT_REVIEW_MAX_RUNTIME_MS,
  fetchReviewSetResults,
} from '@/radia_ai/features/jamaRequirementReviewer/api/review';
import type { RequirementReviewResponse, ReviewHistoryEntry } from '@/types/api';

export const SET_RECOVERY_POLL_MS = 10_000;
/** Tolerates the browser clock running ahead of the server's. */
const CLOCK_SKEW_MS = 30_000;

/** A review the server was running when the page reloaded. */
export interface AwaitedSetReview {
  key: string;
  requirementId: string;
  text: string;
  startedAt: number;
}

interface RecoveryOptions {
  setId: string | null;
  onRecovered: (key: string, result: RequirementReviewResponse) => void;
  /** Called with items whose result never arrived; they need running again. */
  onExpired: (keys: string[]) => void;
  /** Review IDs already shown on the page, so they are never matched twice. */
  knownReviewIds: () => Iterable<string>;
}

function toReviewResponse(entry: ReviewHistoryEntry): RequirementReviewResponse {
  return {
    review_id: entry.review_id,
    overall: entry.overall,
    completion: entry.completion,
    category_results: entry.category_results,
    findings: entry.findings,
    determinism: entry.determinism,
    requirement_text: entry.requirement_text,
    final_recommendation: entry.final_recommendation,
    duration_ms: entry.duration_ms,
  };
}

/**
 * Finds the stored review for an awaited item: same requirement ID, recorded after it started,
 * preferring the same text (IDs can repeat across PDF sections) and a completed review. A failed
 * review is only accepted once the item expires, because the queue retries failures once.
 */
export function pickRecoveredEntry(
  item: AwaitedSetReview,
  entries: ReviewHistoryEntry[],
  claimed: ReadonlySet<string>,
  expired: boolean
): ReviewHistoryEntry | null {
  const text = item.text.trim();
  const score = (entry: ReviewHistoryEntry) =>
    ((entry.requirement_text ?? '').trim() === text ? 2 : 0) +
    (entry.completion.status !== 'failed' ? 1 : 0);
  const best = entries
    .filter(
      (entry) =>
        entry.subject_id === item.requirementId &&
        !claimed.has(entry.review_id) &&
        Date.parse(entry.created_at) >= item.startedAt - CLOCK_SKEW_MS
    )
    .sort((a, b) => score(b) - score(a) || Date.parse(b.created_at) - Date.parse(a.created_at))[0];
  if (!best) return null;
  if (best.completion.status === 'failed' && !expired) return null;
  return best;
}

/**
 * After a reload, waits for reviews the server was still running and fills in their results
 * instead of sending them again. Anything without a result once the server's runtime limit has
 * passed is handed to ``onExpired`` to run again.
 */
export function useSetReviewRecovery(initial: AwaitedSetReview[], options: RecoveryOptions) {
  const [awaiting, setAwaiting] = useState(initial);
  const optionsRef = useRef(options);
  const firstPollRef = useRef(true);
  const { setId } = options;

  useEffect(() => {
    optionsRef.current = options;
  });

  useEffect(() => {
    if (awaiting.length === 0) return;
    if (!setId) {
      optionsRef.current.onExpired(awaiting.map((item) => item.key));
      setAwaiting([]);
      return;
    }

    let cancelled = false;
    const poll = async () => {
      firstPollRef.current = false;
      let entries: ReviewHistoryEntry[] = [];
      try {
        entries = await fetchReviewSetResults(setId);
      } catch {
        // Try again next poll; items still expire on schedule.
      }
      if (cancelled) return;

      const { onRecovered, onExpired, knownReviewIds } = optionsRef.current;
      const claimed = new Set(knownReviewIds());
      const now = Date.now();
      const expired: string[] = [];
      const stillWaiting: AwaitedSetReview[] = [];
      for (const item of awaiting) {
        const isExpired = now - item.startedAt >= REQUIREMENT_REVIEW_MAX_RUNTIME_MS;
        const entry = pickRecoveredEntry(item, entries, claimed, isExpired);
        if (entry) {
          claimed.add(entry.review_id);
          onRecovered(item.key, toReviewResponse(entry));
        } else if (isExpired) {
          expired.push(item.key);
        } else {
          stillWaiting.push(item);
        }
      }
      if (expired.length > 0) onExpired(expired);
      setAwaiting(stillWaiting);
    };

    const timer = window.setTimeout(() => void poll(), firstPollRef.current ? 0 : SET_RECOVERY_POLL_MS);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [awaiting, setId]);

  const cancel = useCallback(() => setAwaiting([]), []);

  return { awaitingKeys: awaiting.map((item) => item.key), cancel };
}
