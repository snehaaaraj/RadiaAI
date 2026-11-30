import { useCallback, useRef, useState } from 'react';
import { createReviewSet } from '@/radia_ai/features/jamaRequirementReviewer/api/review';

/**
 * Owns the server-issued set id that groups every requirement review of one Set Review run.
 * The id is created lazily on the first review; ``initialSetId`` restores it after a reload.
 */
export function useReviewSetId(initialSetId: string | null = null) {
  const [setId, setSetId] = useState<string | null>(initialSetId);
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const setIdRef = useRef<string | null>(initialSetId);
  const pendingRef = useRef<Promise<string | null> | null>(null);
  // Bumped on every reset so a creation that resolves afterwards is discarded.
  const generationRef = useRef(0);

  const reset = useCallback(() => {
    generationRef.current += 1;
    pendingRef.current = null;
    setIdRef.current = null;
    setSetId(null);
    setIsCreating(false);
    setError(null);
  }, []);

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
          setIdRef.current = created.set_id;
          setSetId(created.set_id);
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
    []
  );

  return { setId, isCreating, error, ensureSetId, reset };
}
