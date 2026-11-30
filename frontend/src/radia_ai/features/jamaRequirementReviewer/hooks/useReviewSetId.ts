import { useCallback, useRef, useState } from 'react';
import { createReviewSet } from '@/radia_ai/features/jamaRequirementReviewer/api/review';

export const REVIEW_SET_STORAGE_KEY = 'radia.setReview.activeSet';

/** Server-side set records expire after 10 days; stop reusing a stored id a day earlier. */
const REUSE_MAX_AGE_MS = 9 * 24 * 60 * 60 * 1000;

interface StoredReviewSet {
  setId: string;
  filename: string;
  requirementCount: number;
  createdAt: string;
}

function readStored(): StoredReviewSet | null {
  try {
    const raw = sessionStorage.getItem(REVIEW_SET_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as StoredReviewSet) : null;
  } catch {
    return null;
  }
}

function writeStored(value: StoredReviewSet | null): void {
  try {
    if (value) sessionStorage.setItem(REVIEW_SET_STORAGE_KEY, JSON.stringify(value));
    else sessionStorage.removeItem(REVIEW_SET_STORAGE_KEY);
  } catch {
    // Storage can be unavailable (private mode, quota); the set id still works for this page.
  }
}

/**
 * Owns the server-issued set id that groups every requirement review of one Set Review run.
 * The id is created lazily on the first review, and reused after a page reload in the same tab
 * when the same file (name and requirement count) is uploaded again.
 */
export function useReviewSetId() {
  const [setId, setSetId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const setIdRef = useRef<string | null>(null);
  const pendingRef = useRef<Promise<string | null> | null>(null);
  // Bumped on every reset/upload so a creation that resolves afterwards is discarded.
  const generationRef = useRef(0);

  const apply = useCallback((id: string | null) => {
    setIdRef.current = id;
    setSetId(id);
  }, []);

  const reset = useCallback(() => {
    generationRef.current += 1;
    pendingRef.current = null;
    writeStored(null);
    apply(null);
    setIsCreating(false);
    setError(null);
  }, [apply]);

  /** Call after a file is parsed: resumes the stored set for the same file, else starts fresh. */
  const adoptForUpload = useCallback(
    (filename: string, requirementCount: number) => {
      generationRef.current += 1;
      pendingRef.current = null;
      setIsCreating(false);
      setError(null);
      const stored = readStored();
      const isSameFile =
        stored?.filename === filename && stored.requirementCount === requirementCount;
      const isFresh =
        !!stored && Date.now() - new Date(stored.createdAt).getTime() < REUSE_MAX_AGE_MS;
      if (stored && isSameFile && isFresh) {
        apply(stored.setId);
      } else {
        writeStored(null);
        apply(null);
      }
    },
    [apply]
  );

  /** Resolves to the set id, creating it on first use; resolves null if creation failed. */
  const ensureSetId = useCallback(
    (filename: string, requirementCount: number): Promise<string | null> => {
      if (setIdRef.current) return Promise.resolve(setIdRef.current);
      if (pendingRef.current) return pendingRef.current;

      const generation = generationRef.current;
      setIsCreating(true);
      setError(null);
      const pending = createReviewSet({ filename: filename || null, requirement_count: requirementCount })
        .then((created) => {
          if (generation !== generationRef.current) return null;
          writeStored({
            setId: created.set_id,
            filename,
            requirementCount,
            createdAt: created.created_at,
          });
          apply(created.set_id);
          return created.set_id;
        })
        .catch((err: unknown) => {
          if (generation === generationRef.current) setError(err);
          return null;
        })
        .finally(() => {
          if (generation === generationRef.current) {
            pendingRef.current = null;
            setIsCreating(false);
          }
        });
      pendingRef.current = pending;
      return pending;
    },
    [apply]
  );

  return { setId, isCreating, error, ensureSetId, adoptForUpload, reset };
}
