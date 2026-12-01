import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { JamaRequirement, RequirementReviewResponse } from '@/types/api';
import { normalizeRequirementText } from '@/radia_ai/features/jamaRequirementReviewer/utils/requirementNormalization';
import {
  resetJamaPickerMemory,
  setJamaPickerMemory,
} from '@/radia_ai/features/jamaRequirementReviewer/jamaPickerMemory';
import { REQUIREMENT_REVIEW_RESULT_KEY } from '@/radia_ai/features/jamaRequirementReviewer/persistedReviewKeys';
import RequirementReview from './RequirementReview';

const jama = vi.hoisted(() => ({
  search: vi.fn(),
  requirement: vi.fn(),
  linkRequired: false,
}));

const reviewMutation = vi.hoisted(() => ({
  mutate: vi.fn(),
  reset: vi.fn(),
  isPending: false,
  isError: false,
}));

vi.mock('@/radia_ai/features/jamaRequirementReviewer/hooks/useJama', () => ({
  JAMA_LINK_REQUIRED_CODES: new Set(['JAMA_ACCOUNT_NOT_LINKED']),
  jamaErrorCode: () => (jama.linkRequired ? 'JAMA_ACCOUNT_NOT_LINKED' : undefined),
  useJamaProjects: () => ({ data: { projects: [{ id: 7, name: 'Aircraft' }] } }),
  useJamaRequirementSearch: jama.search,
  useJamaRequirement: jama.requirement,
}));

vi.mock('@/radia_ai/features/jamaRequirementReviewer/hooks/useRequirementReview', () => ({
  useRequirementReview: () => reviewMutation,
}));

vi.mock('@/radia_ai/features/jamaRequirementReviewer/hooks/useReviewHistory', () => ({
  useApplyFindingDisposition: () => ({ mutate: vi.fn() }),
  useApplyRecommendationDecision: () => ({ mutate: vi.fn() }),
  useWriteDecisionToJama: () => ({ mutate: vi.fn(), reset: vi.fn() }),
}));

vi.mock('@/hooks/useNavigationGuard', () => ({ useNavigationGuard: vi.fn() }));
vi.mock('@/radia_ai/features/jamaRequirementReviewer/components/FileUploadZone', () => ({
  FileUploadZone: ({ disabled }: { disabled?: boolean }) => (
    <div data-testid="file-upload" data-disabled={String(Boolean(disabled))}>File upload</div>
  ),
}));
vi.mock('@/hooks/useReviewCompleteSound', () => ({ useReviewCompleteSound: () => vi.fn() }));
vi.mock('@/context/useNavigationGuardContext', () => ({
  useNavigationGuardContext: () => ({ guardedNavigate: vi.fn() }),
}));

const requirement: JamaRequirement = {
  id: 42,
  document_key: 'REQ-42',
  global_id: null,
  name: 'Operational Requirements',
  description: 'The aircraft shall report its status.',
  rationale: '',
  status: null,
  item_type_id: null,
  project_id: 7,
  created_date: null,
  modified_date: null,
  web_url: 'https://example.jamacloud.com/items/42',
  fields: {},
};

const pickedInMemory = {
  projectId: 7,
  inputValue: 'REQ-42 — Operational Requirements',
  selectedRequirement: requirement,
};

const completedReview: RequirementReviewResponse = {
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

const savedForm = {
  requirementId: 'REQ-42',
  requirementLevel: 'Aircraft',
  text: 'The aircraft shall report its status.',
  inputMode: 'paste',
  uploadedFilename: '',
};

function saveForm(form: object) {
  localStorage.setItem('requirement-review-form-state', JSON.stringify({ ...savedForm, ...form }));
}

function expectSharedControlsLocked() {
  for (const name of ['Type / Paste', 'Upload file', 'From Jama', 'Clear Review']) {
    expect(screen.getByRole('button', { name })).toBeDisabled();
  }
  expect(screen.getByRole('combobox', { name: 'Requirement Level' })).toHaveAttribute('aria-disabled', 'true');
}

describe('Individual Requirement Review - retained Jama input', () => {
  beforeEach(() => {
    reviewMutation.isPending = false;
    reviewMutation.isError = false;
    reviewMutation.mutate.mockReset();
    localStorage.clear();
    sessionStorage.clear();
    resetJamaPickerMemory();
    jama.linkRequired = false;
    jama.search.mockReset();
    jama.requirement.mockReset();
    jama.search.mockReturnValue({ data: { results: [requirement] } });
    jama.requirement.mockImplementation((id: number | null) => ({
      data: id === requirement.id ? requirement : undefined,
    }));
  });

  it('shows processing feedback only while the individual AI review is pending', () => {
    const page = render(<RequirementReview />);
    const workspace = screen.getByRole('region', { name: 'Individual requirement review workspace' });
    expect(workspace).toHaveAttribute('aria-busy', 'false');
    expect(screen.queryByRole('status')).not.toBeInTheDocument();

    reviewMutation.isPending = true;
    page.rerender(<RequirementReview />);
    expect(workspace).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByRole('button', { name: 'Run AI review' })).toBeDisabled();
    expect(screen.getByRole('status')).toHaveTextContent('AI review in progress...');

    reviewMutation.isPending = false;
    page.rerender(<RequirementReview />);
    expect(workspace).toHaveAttribute('aria-busy', 'false');
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });

  it('clears processing feedback when the review fails', () => {
    reviewMutation.isPending = true;
    const page = render(<RequirementReview />);
    reviewMutation.isPending = false;
    reviewMutation.isError = true;
    page.rerender(<RequirementReview />);
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Individual requirement review workspace' }))
      .toHaveAttribute('aria-busy', 'false');
  });

  it('locks the typed requirement form while the AI review is pending', () => {
    saveForm({ inputMode: 'paste' });
    const page = render(<RequirementReview />);
    expect(screen.getByRole('textbox', { name: 'Requirement ID' })).toBeEnabled();
    expect(screen.getByPlaceholderText('The subsystem shall ...')).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Clear Review' })).toBeEnabled();

    reviewMutation.isPending = true;
    page.rerender(<RequirementReview />);
    expectSharedControlsLocked();
    expect(screen.getByRole('textbox', { name: 'Requirement ID' })).toBeDisabled();
    expect(screen.getByPlaceholderText('The subsystem shall ...')).toBeDisabled();

    reviewMutation.isPending = false;
    page.rerender(<RequirementReview />);
    expect(screen.getByRole('button', { name: 'From Jama' })).toBeEnabled();
    expect(screen.getByRole('textbox', { name: 'Requirement ID' })).toBeEnabled();
    expect(screen.getByRole('combobox', { name: 'Requirement Level' })).not.toHaveAttribute('aria-disabled', 'true');
  });

  it('locks the uploaded requirement form while the AI review is pending', () => {
    saveForm({ inputMode: 'upload', uploadedFilename: 'spec.txt' });
    const page = render(<RequirementReview />);
    expect(screen.getByTestId('file-upload')).toHaveAttribute('data-disabled', 'false');
    expect(screen.getByLabelText('Extracted text (sent to AI)')).toBeEnabled();

    reviewMutation.isPending = true;
    page.rerender(<RequirementReview />);
    expectSharedControlsLocked();
    expect(screen.getByRole('textbox', { name: 'Requirement ID' })).toBeDisabled();
    expect(screen.getByTestId('file-upload')).toHaveAttribute('data-disabled', 'true');
    expect(screen.getByLabelText('Extracted text (sent to AI)')).toBeDisabled();
  });

  it('locks the Jama requirement form but keeps the open-in-Jama link usable while the AI review is pending', () => {
    saveForm({
      inputMode: 'jama',
      jamaSource: { itemId: 42, documentKey: 'REQ-42', modifiedDate: null, webUrl: requirement.web_url },
    });
    setJamaPickerMemory(pickedInMemory);
    const page = render(<RequirementReview />);
    expect(screen.getByRole('link', { name: 'open in Jama' })).toHaveAttribute('href', requirement.web_url);
    expect(screen.getByLabelText('Requirement text from Jama (sent to AI)')).toBeEnabled();

    reviewMutation.isPending = true;
    page.rerender(<RequirementReview />);
    expectSharedControlsLocked();
    expect(screen.getByRole('combobox', { name: 'Jama project' })).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('combobox', { name: 'Requirement ID' })).toBeDisabled();
    expect(screen.getByLabelText('Requirement text from Jama (sent to AI)')).toBeDisabled();
    expect(screen.getByRole('link', { name: 'open in Jama' })).toHaveAttribute('href', requirement.web_url);
  });

  it('keeps the Link Jama shortcut usable while the AI review is pending', () => {
    jama.linkRequired = true;
    saveForm({ inputMode: 'jama' });
    reviewMutation.isPending = true;
    render(<RequirementReview />);
    expect(screen.getByRole('button', { name: 'Link Jama' })).toBeEnabled();
  });

  it('makes the previous result unclickable while a new AI review runs', () => {
    Element.prototype.scrollIntoView = vi.fn();
    localStorage.setItem(REQUIREMENT_REVIEW_RESULT_KEY, JSON.stringify(completedReview));
    const page = render(<RequirementReview />);
    expect(screen.getByRole('button', { name: 'Export PDF' }).closest('[inert]')).toBeNull();

    reviewMutation.isPending = true;
    page.rerender(<RequirementReview />);
    expect(screen.getByRole('button', { name: 'Export PDF' }).closest('[inert]')).not.toBeNull();

    reviewMutation.isPending = false;
    page.rerender(<RequirementReview />);
    expect(screen.getByRole('button', { name: 'Export PDF' }).closest('[inert]')).toBeNull();
  });

  it('retains a pasted search name across input-tab switches, blur, and page remounts', async () => {
    const first = render(<RequirementReview />);
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    fireEvent.change(screen.getByRole('combobox', { name: 'Requirement ID' }), {
      target: { value: 'Operational Requirements' },
    });
    fireEvent.blur(screen.getByRole('combobox', { name: 'Requirement ID' }));
    expect(screen.getByRole('combobox', { name: 'Requirement ID' }))
      .toHaveValue('Operational Requirements');

    fireEvent.click(screen.getByRole('button', { name: 'Type / Paste' }));
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    expect(screen.getByRole('combobox', { name: 'Requirement ID' }))
      .toHaveValue('Operational Requirements');
    await waitFor(() => expect(jama.search).toHaveBeenLastCalledWith(
      expect.objectContaining({ contains: 'Operational Requirements' }),
    ));

    first.unmount();
    const second = render(<RequirementReview />);
    expect(screen.getByRole('combobox', { name: 'Requirement ID' }))
      .toHaveValue('Operational Requirements');
    expect(localStorage.getItem('requirement-review-form-state')).not.toContain('Operational Requirements');

    // A browser refresh starts with fresh module memory.
    second.unmount();
    resetJamaPickerMemory();
    render(<RequirementReview />);
    expect(screen.getByRole('combobox', { name: 'Requirement ID' })).toHaveValue('');
  });

  it('drops a Jama search saved by earlier builds so it does not survive a refresh', () => {
    localStorage.setItem('requirement-review-form-state', JSON.stringify({
      requirementId: '',
      requirementLevel: 'Aircraft',
      text: '',
      inputMode: 'jama',
      uploadedFilename: '',
      jamaPicker: { projectId: 7, inputValue: 'Operational Requirements', selectedRequirement: null },
    }));
    render(<RequirementReview />);
    expect(screen.getByRole('combobox', { name: 'Requirement ID' })).toHaveValue('');
    expect(localStorage.getItem('requirement-review-form-state')).not.toContain('jamaPicker');
  });

  it('retains the selected requirement and project without replacing edited requirement text', async () => {
    render(<RequirementReview />);
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    fireEvent.mouseDown(screen.getByRole('combobox', { name: 'Jama project' }));
    fireEvent.click(screen.getByRole('option', { name: 'Aircraft' }));
    const search = screen.getByRole('combobox', { name: 'Requirement ID' });
    fireEvent.change(search, { target: { value: 'Operational' } });
    fireEvent.keyDown(search, { key: 'ArrowDown' });
    fireEvent.click(await screen.findByRole('option', { name: /REQ-42/ }));
    const text = await screen.findByLabelText('Requirement text from Jama (sent to AI)');
    fireEvent.change(text, { target: { value: 'Edited requirement text' } });

    fireEvent.click(screen.getByRole('button', { name: 'Upload file' }));
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    expect(screen.getByRole('combobox', { name: 'Requirement ID' }))
      .toHaveValue('REQ-42 — Operational Requirements');
    expect(screen.getByRole('combobox', { name: 'Jama project' })).toHaveTextContent('Aircraft');
    expect(screen.getByLabelText('Requirement text from Jama (sent to AI)'))
      .toHaveValue('Edited requirement text');

    fireEvent.click(screen.getByRole('button', { name: 'Clear Review' }));
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    expect(screen.getByRole('combobox', { name: 'Requirement ID' })).toHaveValue('');
    expect(screen.getByRole('combobox', { name: 'Jama project' })).not.toHaveTextContent('Aircraft');
    expect(screen.queryByLabelText('Requirement text from Jama (sent to AI)')).not.toBeInTheDocument();
  });

  it.each(['From Jama', 'Type / Paste'])(
    'reloads the same requirement after clearing its text in %s',
    async (editingMode) => {
      render(<RequirementReview />);
      fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
      const search = screen.getByRole('combobox', { name: 'Requirement ID' });
      fireEvent.change(search, { target: { value: 'Operational' } });
      fireEvent.keyDown(search, { key: 'ArrowDown' });
      fireEvent.click(await screen.findByRole('option', { name: /REQ-42/ }));
      const importedText = await screen.findByLabelText('Requirement text from Jama (sent to AI)');
      if (editingMode === 'Type / Paste') {
        fireEvent.click(screen.getByRole('button', { name: editingMode }));
      }
      const editor = editingMode === 'Type / Paste'
        ? screen.getByPlaceholderText('The subsystem shall ...')
        : importedText;
      fireEvent.change(editor, { target: { value: '' } });
      if (editingMode === 'Type / Paste') {
        fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
      }
      const searchAgain = screen.getByRole('combobox', { name: 'Requirement ID' });
      expect(searchAgain).toHaveValue('REQ-42');
      expect(screen.getByRole('combobox', { name: 'Jama project' })).toHaveTextContent('Aircraft');
      expect(screen.queryByText(/Loaded REQ-42/)).not.toBeInTheDocument();
      await waitFor(() => expect(jama.search).toHaveBeenLastCalledWith(
        expect.objectContaining({ projectId: 7, contains: 'REQ-42' }),
      ));
      fireEvent.keyDown(searchAgain, { key: 'ArrowDown' });
      fireEvent.click(await screen.findByRole('option', { name: /REQ-42/ }));
      expect(await screen.findByLabelText('Requirement text from Jama (sent to AI)'))
        .toHaveValue(normalizeRequirementText(`Title: ${requirement.name}\n\nDescription: ${requirement.description}`));
      expect(screen.getByRole('button', { name: 'Run AI review' })).toBeEnabled();
    },
  );

  it('restores a previously saved empty Jama form when its requirement is loaded', async () => {
    localStorage.setItem('requirement-review-form-state', JSON.stringify({
      requirementId: 'REQ-42',
      requirementLevel: 'Aircraft',
      text: '',
      inputMode: 'jama',
      uploadedFilename: '',
      jamaSource: { itemId: 42, documentKey: 'REQ-42', modifiedDate: null, webUrl: requirement.web_url },
    }));
    setJamaPickerMemory(pickedInMemory);
    render(<RequirementReview />);
    expect(await screen.findByLabelText('Requirement text from Jama (sent to AI)'))
      .toHaveValue(normalizeRequirementText(`Title: ${requirement.name}\n\nDescription: ${requirement.description}`));
  });

  it('does not show the loading message while a loaded requirement refreshes in the background', async () => {
    jama.requirement.mockImplementation((id: number | null) => ({
      data: id === requirement.id ? requirement : undefined,
      isFetching: id === requirement.id,
      isLoading: false,
    }));
    localStorage.setItem('requirement-review-form-state', JSON.stringify({
      requirementId: 'REQ-42',
      requirementLevel: 'Aircraft',
      text: '',
      inputMode: 'jama',
      uploadedFilename: '',
      jamaSource: null,
    }));
    setJamaPickerMemory(pickedInMemory);
    render(<RequirementReview />);
    expect(await screen.findByText(/Loaded REQ-42/)).toBeInTheDocument();
    expect(screen.queryByText('Loading requirement from Jama…')).not.toBeInTheDocument();
  });

  it.each([7, null])('populates the project after selecting a pasted requirement name (search project ID: %s)', async (projectId) => {
    jama.search.mockReturnValue({
      data: { results: [{ ...requirement, project_id: projectId }] },
    });
    jama.requirement.mockReturnValue({ data: undefined });
    const page = render(<RequirementReview />);
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    const search = screen.getByRole('combobox', { name: 'Requirement ID' });
    fireEvent.change(search, { target: { value: requirement.name } });
    fireEvent.keyDown(search, { key: 'ArrowDown' });
    fireEvent.click(await screen.findByRole('option', { name: /REQ-42/ }));

    if (projectId != null) {
      expect(screen.getByRole('combobox', { name: 'Jama project' })).toHaveTextContent('Aircraft');
    } else {
      expect(screen.getByRole('combobox', { name: 'Jama project' })).not.toHaveTextContent('Aircraft');
    }

    jama.requirement.mockImplementation((id: number | null) => ({
      data: id === requirement.id ? requirement : undefined,
    }));
    page.rerender(<RequirementReview />);
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Jama project' }))
      .toHaveTextContent('Aircraft'));
    expect(screen.getByLabelText('Requirement text from Jama (sent to AI)'))
      .toHaveValue(normalizeRequirementText(`Title: ${requirement.name}\n\nDescription: ${requirement.description}`));
    expect(jama.search).toHaveBeenLastCalledWith(expect.objectContaining({ projectId: 7 }));

    fireEvent.click(screen.getByRole('button', { name: 'Upload file' }));
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    expect(screen.getByRole('combobox', { name: 'Jama project' })).toHaveTextContent('Aircraft');

    fireEvent.mouseDown(screen.getByRole('combobox', { name: 'Jama project' }));
    fireEvent.click(screen.getByRole('option', { name: 'All projects' }));
    expect(jama.search).toHaveBeenLastCalledWith(expect.objectContaining({ projectId: undefined }));
    expect(screen.getByRole('combobox', { name: 'Jama project' })).not.toHaveTextContent('Aircraft');
  });

  it('keeps the project filter when clearing a requirement or selecting one without a project ID', async () => {
    const requirementWithoutProject = { ...requirement, project_id: null };
    jama.search.mockReturnValue({ data: { results: [requirementWithoutProject] } });
    jama.requirement.mockImplementation((id: number | null) => ({
      data: id === requirement.id ? requirementWithoutProject : undefined,
    }));
    render(<RequirementReview />);
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));
    fireEvent.mouseDown(screen.getByRole('combobox', { name: 'Jama project' }));
    fireEvent.click(screen.getByRole('option', { name: 'Aircraft' }));
    const search = screen.getByRole('combobox', { name: 'Requirement ID' });
    fireEvent.change(search, { target: { value: requirement.name } });
    fireEvent.keyDown(search, { key: 'ArrowDown' });
    fireEvent.click(await screen.findByRole('option', { name: /REQ-42/ }));
    expect(screen.getByRole('combobox', { name: 'Jama project' })).toHaveTextContent('Aircraft');
    fireEvent.click(screen.getByTitle('Clear'));
    expect(search).toHaveValue('');
    expect(screen.getByRole('combobox', { name: 'Jama project' })).toHaveTextContent('Aircraft');
  });

  it('uses the Jama search as the Requirement ID field and sends the loaded item ID', async () => {
    render(<RequirementReview />);
    fireEvent.change(screen.getByRole('textbox', { name: 'Requirement ID' }), { target: { value: 'TYPED-1' } });
    fireEvent.click(screen.getByRole('button', { name: 'From Jama' }));

    expect(screen.queryByRole('textbox', { name: 'Requirement ID' })).not.toBeInTheDocument();
    const project = screen.getByRole('combobox', { name: 'Jama project' });
    const level = screen.getByRole('combobox', { name: 'Requirement Level' });
    const search = screen.getByRole('combobox', { name: 'Requirement ID' });
    expect(project.compareDocumentPosition(level) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(level.compareDocumentPosition(search) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    fireEvent.change(search, { target: { value: 'REQ-42' } });
    fireEvent.keyDown(search, { key: 'ArrowDown' });
    fireEvent.click(await screen.findByRole('option', { name: /REQ-42/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Run AI review' }));
    expect(reviewMutation.mutate).toHaveBeenLastCalledWith(
      expect.objectContaining({ requirement_id: 'REQ-42', jama_item_id: 42 }),
      expect.anything(),
    );

    fireEvent.click(screen.getByTitle('Clear'));
    fireEvent.click(screen.getByRole('button', { name: 'Type / Paste' }));
    expect(screen.getByRole('textbox', { name: 'Requirement ID' })).toHaveValue('');
  });

  it('restores older saved forms that have no Jama picker state', () => {
    localStorage.setItem('requirement-review-form-state', JSON.stringify({
      requirementId: '',
      requirementLevel: 'Aircraft',
      text: '',
      inputMode: 'jama',
      uploadedFilename: '',
    }));
    render(<RequirementReview />);
    expect(screen.getByRole('combobox', { name: 'Requirement ID' })).toHaveValue('');
  });
});
