import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  createReviewSet,
  reviewRequirement,
} from '@/radia_ai/features/jamaRequirementReviewer/api/review';
import type { ParsedRequirement } from '@/radia_ai/features/jamaRequirementReviewer/utils/pdfRequirementParser';
import type { RequirementReviewInput, RequirementReviewResponse } from '@/types/api';
import SetReview from './SetReview';

vi.mock('@/radia_ai/features/jamaRequirementReviewer/api/review', () => ({
  createReviewSet: vi.fn(),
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
    sessionStorage.clear();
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
