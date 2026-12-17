import apiClient from '@/api/client';
import type {
  APIResponse,
  ApplyFindingDispositionRequest,
  ApplyRecommendationDecisionRequest,
  CreateReviewSetRequest,
  DeltaReviewInput,
  DeltaReviewResponse,
  RequirementReviewInput,
  RequirementReviewResponse,
  ReviewHistoryEntry,
  ReviewHistoryListResponse,
  ReviewSet,
  ReviewWorkflow,
  StandardsResponse,
} from '@/types/api';

/**
 * A review also synthesizes the final recommendation, so it can take longer than the default.
 * Kept just under Azure Container Apps' 240s ingress limit so the browser reports a timeout
 * itself instead of a gateway error.
 */
const REQUIREMENT_REVIEW_TIMEOUT_MS = 230_000;

/** How long after a review starts the server can still record its result (Azure's 240s limit plus margin). */
export const REQUIREMENT_REVIEW_MAX_RUNTIME_MS = 260_000;

export async function reviewRequirement(
  payload: RequirementReviewInput,
  idempotencyKey?: string
): Promise<RequirementReviewResponse> {
  const { data } = await apiClient.post<APIResponse<RequirementReviewResponse>>(
    '/review/requirement',
    payload,
    {
      timeout: REQUIREMENT_REVIEW_TIMEOUT_MS,
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
    }
  );
  return data.data;
}

/** Start a set review run; its set_id is sent with every requirement review in the set. */
export async function createReviewSet(payload: CreateReviewSetRequest): Promise<ReviewSet> {
  const { data } = await apiClient.post<APIResponse<ReviewSet>>('/review/sets', payload);
  return data.data;
}

/** Every review the server recorded for one of the caller's sets, newest first. */
export async function fetchReviewSetResults(setId: string): Promise<ReviewHistoryEntry[]> {
  const { data } = await apiClient.get<APIResponse<ReviewHistoryListResponse>>(
    `/review/sets/${encodeURIComponent(setId)}/results`
  );
  return data.data.entries;
}

export async function reviewDelta(payload: DeltaReviewInput): Promise<DeltaReviewResponse> {
  const { data } = await apiClient.post<APIResponse<DeltaReviewResponse>>('/review/delta', payload);
  return data.data;
}

export async function fetchStandards(): Promise<StandardsResponse> {
  const { data } = await apiClient.get<APIResponse<StandardsResponse>>('/standards');
  return data.data;
}

export async function fetchReviewHistory(
  workflow?: ReviewWorkflow,
  limit = 100
): Promise<ReviewHistoryListResponse> {
  const { data } = await apiClient.get<APIResponse<ReviewHistoryListResponse>>('/review/history', {
    params: { workflow, limit },
  });
  return data.data;
}

export async function applyFindingDisposition(
  reviewId: string,
  payload: ApplyFindingDispositionRequest
): Promise<ReviewHistoryEntry> {
  const { data } = await apiClient.post<APIResponse<ReviewHistoryEntry>>(
    `/review/history/${reviewId}/disposition`,
    payload
  );
  return data.data;
}

export async function applyRecommendationDecision(
  reviewId: string,
  payload: ApplyRecommendationDecisionRequest
): Promise<ReviewHistoryEntry> {
  const { data } = await apiClient.post<APIResponse<ReviewHistoryEntry>>(
    `/review/history/${reviewId}/decision`,
    payload
  );
  return data.data;
}

/** Write the Description approved by the saved decision back to the reviewed Jama item. */
export async function writeDecisionToJama(reviewId: string): Promise<ReviewHistoryEntry> {
  const { data } = await apiClient.post<APIResponse<ReviewHistoryEntry>>(
    `/review/history/${reviewId}/jama-write`
  );
  return data.data;
}
