import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  createReviewSet,
  fetchReviewSetResults,
  reviewRequirement,
} from '@/radia_ai/features/jamaRequirementReviewer/api/review';
import type { ParsedRequirement } from '@/radia_ai/features/jamaRequirementReviewer/utils/pdfRequirementParser';
import type { RequirementReviewInput, RequirementReviewResponse, ReviewHistoryEntry } from '@/types/api';
import { SET_REVIEW_STATE_KEY } from '@/radia_ai/features/jamaRequirementReviewer/persistedReviewKeys';
import SetReview from './SetReview';

vi.mock('@/radia_ai/features/jamaRequirementReviewer/api/review', () => ({
  REQUIREMENT_REVIEW_MAX_RUNTIME_MS: 260_000,
  createReviewSet: vi.fn(),
  fetchReviewSetResults: vi.fn(),
  reviewRequirement: vi.fn(),
}));
vi.mock('@/radia_ai/features/jamaRequirementReviewer/utils/pdfRequirementParser', () => ({
  parseRequirementsFromPdf: vi.fn(async (): Promise<ParsedRequirement[]> => [
    { id: 'WR-ACR-001', title: 'First', text: 'The aircraft shall fly.', rawText: 'The aircraft shall fly.', section: '' },
    { id: 'WR-ACR-002', title: 'Second', text: 'The aircraft shall land.', rawText: 'The aircraft shall land.', section: '' },
  ]),
}));
vi.mock('@/radia_ai/features/jamaRequirementReviewer/hooks/useReviewHistory', () => ({
  useApplyRecommendationDecision: () => ({ mutate: vi.fn(), isPending: false }),
}));
vi.mock('@/hooks/useNavigationGuard', () => ({ useNavigationGuard: vi.fn() }));

const reviewResponse: RequirementReviewResponse = {
  review_id: 'rev-1',
  overall: 'Acceptable',
  completion: { status: 'complete', reason: null, message: '' },
  category_results: [],
  findings: [],
  determinism: {
    reviewer_bundle_version: '1',
    prompt_versions: {},
    standards_versions: {},
    config_hash: '',
    config_snapshot: { temperature: 0, max_tokens: 0, retrieval_top_k: 0 },
  },
};

const SET_ID = 'set-11111111-1111-4111-8111-111111111111';

describe('Set Review - set ID', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.mocked(createReviewSet).mockReset();
    vi.mocked(reviewRequirement).mockReset();
    vi.mocked(createReviewSet).mockResolvedValue({
      set_id: SET_ID,
      created_at: new Date().toISOString(),
      requirement_count: 2,
    });
    vi.mocked(reviewRequirement).mockResolvedValue(reviewResponse);
  });

  it('sends one server-issued set ID with every requirement review in the set', async () => {
    const { container } = render(<SetReview />);
    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(['%PDF'], 'spec.pdf')] } });

    fireEvent.click(await screen.findByRole('button', { name: /Run AI Review on all requirements/ }));

    await waitFor(() => expect(reviewRequirement).toHaveBeenCalledTimes(2));
    expect(createReviewSet).toHaveBeenCalledWith({ filename: 'spec.pdf', requirement_count: 2 });
    const payloads = vi.mocked(reviewRequirement).mock.calls.map(([payload]) => payload);
    expect(payloads.map((p: RequirementReviewInput) => p.set_id)).toEqual([SET_ID, SET_ID]);
    expect(await screen.findAllByText(`Set ID: ${SET_ID}`)).not.toHaveLength(0);
  });
});

describe('Set Review - survives a browser reload', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.mocked(createReviewSet).mockReset();
    vi.mocked(reviewRequirement).mockReset();
    vi.mocked(fetchReviewSetResults).mockReset();
    vi.mocked(reviewRequirement).mockResolvedValue(reviewResponse);
  });

  const historyEntry = (overrides: Partial<ReviewHistoryEntry>): ReviewHistoryEntry => ({
    ...reviewResponse,
    review_id: 'rev-x',
    workflow: 'set',
    subject_id: null,
    created_at: new Date().toISOString(),
    dispositions: [],
    finding_to_requirement_map: {},
    set_id: SET_ID,
    ...overrides,
  });

  const requirement = (n: number): ParsedRequirement => ({
    id: `WR-ACR-00${n}`,
    title: `Req ${n}`,
    text: `The aircraft shall do ${n}.`,
    rawText: `The aircraft shall do ${n}.`,
    section: '',
  });

  const saveSnapshot = (statuses: Record<string, unknown>) =>
    localStorage.setItem(
      SET_REVIEW_STATE_KEY,
      JSON.stringify({
        filename: 'spec.pdf',
        requirements: Object.keys(statuses).map((_, i) => requirement(i + 1)),
        activeIndex: 0,
        showSummary: false,
        setId: SET_ID,
        statuses,
      })
    );

  const savedState = (key: string) =>
    JSON.parse(localStorage.getItem(SET_REVIEW_STATE_KEY) ?? '{}').statuses?.[key];

  it('saves progress while running and clears it when the page is left', async () => {
    vi.mocked(createReviewSet).mockResolvedValue({
      set_id: SET_ID,
      created_at: new Date().toISOString(),
      requirement_count: 2,
    });
    const page = render(<SetReview />);
    const input = page.container.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(['%PDF'], 'spec.pdf')] } });
    fireEvent.click(await screen.findByRole('button', { name: /Run AI Review on all requirements/ }));

    await waitFor(() => {
      const saved = JSON.parse(localStorage.getItem(SET_REVIEW_STATE_KEY) ?? 'null');
      expect(saved?.setId).toBe(SET_ID);
      expect(Object.values(saved?.statuses ?? {}).map((s) => (s as { state: string }).state)).toEqual([
        'done',
        'done',
      ]);
    });

    // Leaving the page (only possible after "Yes, discard") unmounts it.
    page.unmount();
    expect(localStorage.getItem(SET_REVIEW_STATE_KEY)).toBeNull();
  });

  it('keeps finished results and waits for in-flight reviews instead of sending them again', async () => {
    vi.mocked(fetchReviewSetResults).mockResolvedValue([
      historyEntry({ review_id: 'rev-server', subject_id: 'WR-ACR-002', created_at: new Date().toISOString() }),
    ]);
    saveSnapshot({
      '0:WR-ACR-001': { state: 'done', result: reviewResponse },
      '1:WR-ACR-002': { state: 'reviewing', startedAt: Date.now() - 5_000 },
      '2:WR-ACR-003': { state: 'queued' },
      '3:WR-ACR-004': {
        state: 'error',
        error: { code: 'TIMEOUT_ERROR', message: 'Timed out', detail: {}, requestId: 'r1', raw: null },
      },
    });

    render(<SetReview />);

    expect(screen.getByText('spec.pdf')).toBeInTheDocument();
    expect(screen.getAllByText(`Set ID: ${SET_ID}`)).not.toHaveLength(0);
    // The in-flight review's result comes from the server, not a second request.
    await waitFor(() => expect(savedState('1:WR-ACR-002')).toMatchObject({ state: 'done', result: { review_id: 'rev-server' } }));
    expect(fetchReviewSetResults).toHaveBeenCalledWith(SET_ID);
    // Only the queued review, which was never sent, starts again.
    await waitFor(() => expect(reviewRequirement).toHaveBeenCalledTimes(1));
    expect(reviewRequirement).toHaveBeenCalledWith(
      expect.objectContaining({ requirement_id: 'WR-ACR-003', set_id: SET_ID }),
      expect.any(String)
    );
    expect(createReviewSet).not.toHaveBeenCalled();
    expect(screen.getByText(/TIMEOUT_ERROR: Timed out/)).toBeInTheDocument();
  });

  it('re-runs an in-flight review only once the server could no longer finish it', async () => {
    vi.mocked(fetchReviewSetResults).mockResolvedValue([]);
    saveSnapshot({
      '0:WR-ACR-001': { state: 'done', result: reviewResponse },
      '1:WR-ACR-002': { state: 'reviewing', startedAt: Date.now() - 10 * 60_000 },
    });

    render(<SetReview />);

    await waitFor(() => expect(reviewRequirement).toHaveBeenCalledTimes(1));
    expect(reviewRequirement).toHaveBeenCalledWith(
      expect.objectContaining({ requirement_id: 'WR-ACR-002' }),
      expect.any(String)
    );
  });
});
