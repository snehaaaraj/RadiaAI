import { SET_REVIEW_STATE_KEY } from '@/radia_ai/features/jamaRequirementReviewer/persistedReviewKeys';
import type {
  SetReviewItemError,
  SetReviewItemStatus,
} from '@/radia_ai/features/jamaRequirementReviewer/hooks/useSetReviewQueue';
import type { ParsedRequirement } from '@/radia_ai/features/jamaRequirementReviewer/utils/pdfRequirementParser';

/** Everything needed to rebuild the Set Review page after a browser reload. */
export interface PersistedSetReview {
  filename: string;
  requirements: ParsedRequirement[];
  activeIndex: number;
  showSummary: boolean;
  setId: string | null;
  statuses: Record<string, SetReviewItemStatus>;
}

export interface RestoredStatuses {
  statuses: Record<string, SetReviewItemStatus>;
  /** Items that were queued but never sent; they start again straight away. */
  interruptedKeys: string[];
  /** Items the server was already reviewing; they stay "reviewing" while the page awaits their result. */
  inFlight: Array<{ key: string; startedAt: number }>;
}

/** The original rejection (e.g. an Axios error) is not serializable; keep its structured info. */
function persistableError(error: SetReviewItemError): SetReviewItemError {
  return {
    ...error,
    raw: {
      error: { code: error.code, message: error.message, detail: error.detail },
      request_id: error.requestId,
    },
  };
}

export function loadSetReview(): PersistedSetReview | null {
  try {
    const raw = window.localStorage.getItem(SET_REVIEW_STATE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as PersistedSetReview;
    if (!Array.isArray(parsed.requirements) || parsed.requirements.length === 0) return null;
    return {
      filename: typeof parsed.filename === 'string' ? parsed.filename : '',
      requirements: parsed.requirements,
      activeIndex: Number.isInteger(parsed.activeIndex) ? parsed.activeIndex : 0,
      showSummary: parsed.showSummary === true,
      setId: typeof parsed.setId === 'string' ? parsed.setId : null,
      statuses: parsed.statuses && typeof parsed.statuses === 'object' ? parsed.statuses : {},
    };
  } catch {
    return null;
  }
}

/** Returns false when the browser refused to store it (usually the storage quota). */
export function saveSetReview(state: PersistedSetReview): boolean {
  const statuses: Record<string, SetReviewItemStatus> = {};
  for (const [key, status] of Object.entries(state.statuses)) {
    statuses[key] = status.error ? { ...status, error: persistableError(status.error) } : status;
  }
  try {
    window.localStorage.setItem(SET_REVIEW_STATE_KEY, JSON.stringify({ ...state, statuses }));
    return true;
  } catch {
    return false;
  }
}

export function clearSetReview(): void {
  try {
    window.localStorage.removeItem(SET_REVIEW_STATE_KEY);
  } catch {
    // Storage unavailable; nothing to clear.
  }
}

/**
 * Completed and failed items come back as they were. A review the server had already started
 * keeps running there after a reload, so it is awaited rather than sent again; queued items
 * were never sent and are restarted.
 */
export function restoreStatuses(saved: Record<string, SetReviewItemStatus> | undefined): RestoredStatuses {
  const statuses: Record<string, SetReviewItemStatus> = {};
  const interruptedKeys: string[] = [];
  const inFlight: RestoredStatuses['inFlight'] = [];
  for (const [key, status] of Object.entries(saved ?? {})) {
    if (status.state === 'queued') {
      statuses[key] = { state: 'pending' };
      interruptedKeys.push(key);
    } else if (status.state === 'reviewing') {
      const startedAt = typeof status.startedAt === 'number' ? status.startedAt : 0;
      statuses[key] = { state: 'reviewing', startedAt };
      inFlight.push({ key, startedAt });
    } else {
      statuses[key] = status;
    }
  }
  return { statuses, interruptedKeys, inFlight };
}
