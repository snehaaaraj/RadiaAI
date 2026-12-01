import { useEffect, useMemo, useRef, useState } from 'react';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Divider from '@mui/material/Divider';
import Grid from '@mui/material/Grid2';
import MenuItem from '@mui/material/MenuItem';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Typography from '@mui/material/Typography';
import { CategoryScoreGrid } from '@/radia_ai/features/jamaRequirementReviewer/components/CategoryScoreGrid';
import { FileUploadZone } from '@/radia_ai/features/jamaRequirementReviewer/components/FileUploadZone';
import { FinalRecommendationPanel } from '@/radia_ai/features/jamaRequirementReviewer/components/FinalRecommendationPanel';
import {
  JamaRequirementPicker,
  type JamaRequirementPickerState,
} from '@/radia_ai/features/jamaRequirementReviewer/components/JamaRequirementPicker';
import { ReviewChangeSet } from '@/radia_ai/features/jamaRequirementReviewer/components/ReviewChangeSet';
import { ReviewIncompleteNotice } from '@/radia_ai/features/jamaRequirementReviewer/components/ReviewIncompleteNotice';
import { ReviewResultHero } from '@/radia_ai/features/jamaRequirementReviewer/components/ReviewResultHero';
import { useRequirementReview } from '@/radia_ai/features/jamaRequirementReviewer/hooks/useRequirementReview';
import { useApplyFindingDisposition, useApplyRecommendationDecision, useWriteDecisionToJama } from '@/radia_ai/features/jamaRequirementReviewer/hooks/useReviewHistory';
import {
  REQUIREMENT_REVIEW_FORM_KEY,
  REQUIREMENT_REVIEW_RESULT_KEY,
  purgeLegacyReviewResults,
} from '@/radia_ai/features/jamaRequirementReviewer/persistedReviewKeys';
import {
  EMPTY_JAMA_PICKER_STATE,
  getJamaPickerMemory,
  resetJamaPickerMemory,
  setJamaPickerMemory,
} from '@/radia_ai/features/jamaRequirementReviewer/jamaPickerMemory';
import { useNavigationGuard } from '@/hooks/useNavigationGuard';
import { useReviewCompleteSound } from '@/hooks/useReviewCompleteSound';
import { usePersistentState } from '@/hooks/usePersistentState';
import type { RequirementReviewResponse } from '@/types/api';
import type { JamaRequirement } from '@/types/api';
import { ErrorDisplay } from '@/components/ErrorDisplay';
import { getApiErrorMessage } from '@/utils/apiErrorMessage';
import { normalizeRequirementLevel, REQUIREMENT_LEVELS } from '@/utils/requirementLevels';
import { normalizeRequirementText } from '@/radia_ai/features/jamaRequirementReviewer/utils/requirementNormalization';
import { getReviewQualityScore } from '@/utils/reviewQuality';
import { isReviewFailed } from '@/utils/reviewCompletion';
import { exportReviewToPdf } from '@/radia_ai/features/jamaRequirementReviewer/utils/reviewPdfExport';
import FileDownloadIcon from '@mui/icons-material/FileDownload';
import { requirementReviewStyles } from './RequirementReview.styles';

type InputMode = 'paste' | 'upload' | 'jama';
type JamaSource = { itemId: number; documentKey: string | null; modifiedDate: string | null; webUrl: string | null };
type RequirementReviewFormState = {
  requirementId: string;
  requirementLevel: string;
  text: string;
  inputMode: InputMode;
  uploadedFilename: string;
  /** The Jama item currently loaded into the form. */
  jamaSource?: JamaSource | null;
  /** The Jama item the displayed review result was run on (the write-back target). */
  reviewedJamaSource?: JamaSource | null;
};

const DEFAULT_FORM_STATE: RequirementReviewFormState = {
  requirementId: '',
  requirementLevel: 'Aircraft',
  text: '',
  inputMode: 'paste',
  uploadedFilename: '',
  jamaSource: null,
  reviewedJamaSource: null,
};

const DISPOSITION_SAVED_KEY = 'requirement-review-disposition-saved';

export default function RequirementReview() {
  const { state: formState, setState: setFormState, clear: clearFormState } = usePersistentState<RequirementReviewFormState>({
    key: REQUIREMENT_REVIEW_FORM_KEY,
    initialValue: DEFAULT_FORM_STATE,
  });
  const { state: persistedResult, setState: setPersistedResult, clear: clearPersistedResult } = usePersistentState<RequirementReviewResponse | null>({
    key: REQUIREMENT_REVIEW_RESULT_KEY,
    initialValue: null,
  });
  const [requirementId, setRequirementId] = useState(formState.requirementId);
  const [requirementLevel, setRequirementLevel] = useState<string>(
    normalizeRequirementLevel(formState.requirementLevel)
  );
  const [text, setText] = useState(formState.text);
  const [inputMode, setInputMode] = useState<InputMode>(formState.inputMode);
  const [uploadedFilename, setUploadedFilename] = useState(formState.uploadedFilename);
  const [jamaSource, setJamaSource] = useState<JamaSource | null>(formState.jamaSource ?? null);
  const [reviewedJamaSource, setReviewedJamaSource] = useState<JamaSource | null>(
    formState.reviewedJamaSource ?? null
  );
  const [jamaPicker, setJamaPicker] = useState<JamaRequirementPickerState>(getJamaPickerMemory);
  useEffect(() => {
    setJamaPickerMemory(jamaPicker);
  }, [jamaPicker]);

  const {
    mutate: runReview,
    data: result,
    reset: resetResult,
    isPending,
    isError,
    error,
  } = useRequirementReview();
  const { mutate: applyDisposition, isPending: isApplyingDisposition } = useApplyFindingDisposition();
  const { mutate: applyDecision, isPending: isApplyingDecision } = useApplyRecommendationDecision();
  const {
    mutate: writeToJama,
    data: jamaWriteEntry,
    error: jamaWriteMutationError,
    isPending: isWritingToJama,
    reset: resetJamaWrite,
  } = useWriteDecisionToJama();
  const playReviewCompleteSound = useReviewCompleteSound();

  // On mount: if disposition was saved last time, clear all review data
  useEffect(() => {
    purgeLegacyReviewResults();
    // Earlier builds saved the Jama search with the form; it must not outlive a refresh.
    setFormState((current) => {
      if (!('jamaPicker' in current)) return current;
      const next: Record<string, unknown> = { ...current };
      delete next.jamaPicker;
      return next as RequirementReviewFormState;
    });
    if (sessionStorage.getItem(DISPOSITION_SAVED_KEY) === 'true') {
      sessionStorage.removeItem(DISPOSITION_SAVED_KEY);
      clearFormState();
      clearPersistedResult();
      setJamaPicker(EMPTY_JAMA_PICKER_STATE);
      setRequirementId(DEFAULT_FORM_STATE.requirementId);
      setRequirementLevel(DEFAULT_FORM_STATE.requirementLevel);
      setText(DEFAULT_FORM_STATE.text);
      setInputMode(DEFAULT_FORM_STATE.inputMode);
      setUploadedFilename(DEFAULT_FORM_STATE.uploadedFilename);
      setJamaSource(null);
      setReviewedJamaSource(null);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const canSubmit = useMemo(() => text.trim().length > 0, [text]);
  const activeResult = result ?? persistedResult;
  const resultRef = useRef<HTMLDivElement | null>(null);

  const dispositionSavedThisSession = sessionStorage.getItem(DISPOSITION_SAVED_KEY) === 'true';

  // Guard navigation: dirty while input exists or result is unacknowledged.
  // Once the user saves a disposition, the result is considered acknowledged.
  const isDirty = (text.trim().length > 0 || !!activeResult || isPending) && !dispositionSavedThisSession;
  useNavigationGuard(isDirty);

  // Track isDirty in a ref so the unmount cleanup can read the latest value.
  const isDirtyRef = useRef(isDirty);
  useEffect(() => { isDirtyRef.current = isDirty; }, [isDirty]);

  // When the user discards (navigates away while dirty), clear persisted state
  // so returning to this page starts fresh instead of restoring stale data.
  useEffect(() => {
    return () => {
      if (isDirtyRef.current) {
        resetJamaPickerMemory();
        localStorage.removeItem(REQUIREMENT_REVIEW_FORM_KEY);
        localStorage.removeItem(REQUIREMENT_REVIEW_RESULT_KEY);
        sessionStorage.removeItem(DISPOSITION_SAVED_KEY);
      }
    };
  }, []);

  const updateFormState = (next: Partial<RequirementReviewFormState>) => {
    setFormState((current) => ({ ...current, ...next }));
  };

  useEffect(() => {
    if (!activeResult) return;
    resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [activeResult]);

  const handleFileContent = (content: string, filename: string) => {
    const normalized = normalizeRequirementText(content);
    setText(normalized);
    setUploadedFilename(filename);
    setJamaSource(null);
    updateFormState({ text: normalized, uploadedFilename: filename, jamaSource: null });
  };

  const handleClearFile = () => {
    setText('');
    setUploadedFilename('');
    updateFormState({ text: '', uploadedFilename: '' });
  };

  const handleTextChange = (nextText: string) => {
    setText(nextText);
    if (!nextText.trim() && jamaSource) {
      setJamaSource(null);
      updateFormState({ text: nextText, jamaSource: null });
      const selected = jamaPicker.selectedRequirement;
      if (selected?.id === jamaSource.itemId) {
        setJamaPicker({
          ...jamaPicker,
          selectedRequirement: null,
          inputValue: selected.document_key || selected.name || '',
        });
      }
      return;
    }
    updateFormState({ text: nextText });
  };

  const handleJamaRequirementSelected = (requirement: JamaRequirement) => {
    // Remounting the picker must not replace edits to an already loaded item.
    if (jamaSource?.itemId === requirement.id && text.trim()) return;
    const nextId = requirement.document_key ?? String(requirement.id);
    const parts = [
      requirement.name ? `Title: ${requirement.name}` : '',
      requirement.description ? `Description: ${requirement.description}` : '',
      requirement.rationale ? `Rationale: ${requirement.rationale}` : '',
    ].filter(
      (part) => part.trim().length > 0
    );
    const nextText = normalizeRequirementText(parts.join('\n\n'));
    const nextJamaSource: JamaSource = {
      itemId: requirement.id,
      documentKey: requirement.document_key,
      modifiedDate: requirement.modified_date,
      webUrl: requirement.web_url,
    };
    setRequirementId(nextId);
    setText(nextText);
    setUploadedFilename('');
    setJamaSource(nextJamaSource);
    updateFormState({ requirementId: nextId, text: nextText, uploadedFilename: '', jamaSource: nextJamaSource });
  };

  const handleJamaSelectionCleared = () => {
    setRequirementId('');
    updateFormState({ requirementId: '' });
  };

  const handleClearAll = () => {
    clearFormState();
    clearPersistedResult();
    sessionStorage.removeItem(DISPOSITION_SAVED_KEY);
    setJamaPicker(EMPTY_JAMA_PICKER_STATE);
    setRequirementId(DEFAULT_FORM_STATE.requirementId);
    setRequirementLevel(DEFAULT_FORM_STATE.requirementLevel);
    setText(DEFAULT_FORM_STATE.text);
    setInputMode(DEFAULT_FORM_STATE.inputMode);
    setUploadedFilename(DEFAULT_FORM_STATE.uploadedFilename);
    setJamaSource(null);
    setReviewedJamaSource(null);
    resetResult();
    resetJamaWrite();
  };

  // From Jama has no separate ID field: the ID comes from the requirement loaded from Jama.
  const effectiveRequirementId = inputMode === 'jama' && !jamaSource ? '' : requirementId;

  const submitReview = () => {
    if (!text.trim()) return;
    // Only a requirement still loaded from Jama is a valid write-back target.
    const source = inputMode === 'jama' ? jamaSource : null;
    runReview(
      {
        requirement_id: effectiveRequirementId || undefined,
        requirement_level: requirementLevel,
        text: text.trim(),
        jama_item_id: source?.itemId ?? null,
        jama_modified_date: source?.modifiedDate ?? null,
      },
      {
        onSuccess: (response) => {
          setPersistedResult(response);
          setReviewedJamaSource(source);
          updateFormState({ reviewedJamaSource: source });
          resetJamaWrite();
          // Don't signal "review complete" for a review that never ran.
          if (!isReviewFailed(response.completion)) {
            playReviewCompleteSound();
          }
        },
      }
    );
  };

  const reviewFailed = activeResult ? isReviewFailed(activeResult.completion) : false;

  const handleExportPdf = () => {
    if (!activeResult) return;
    exportReviewToPdf({
      requirementId: effectiveRequirementId || 'requirement',
      requirementText: text,
      result: activeResult,
      metadata: [
        { label: 'Requirement ID', value: effectiveRequirementId || 'Not provided' },
        { label: 'Level', value: requirementLevel },
      ],
    });
  };

  // React 18's typings have no `inert`; an empty string renders the attribute.
  const lockPreviousResult = isPending ? { inert: '' } : undefined;

  const requirementLevelField = (
    <TextField
      select
      size="small"
      fullWidth
      label="Requirement Level"
      value={requirementLevel}
      disabled={isPending}
      onChange={(event) => {
        const nextValue = normalizeRequirementLevel(event.target.value);
        setRequirementLevel(nextValue);
        updateFormState({ requirementLevel: nextValue });
      }}
    >
      {REQUIREMENT_LEVELS.map((level) => (
        <MenuItem key={level} value={level}>
          {level}
        </MenuItem>
      ))}
    </TextField>
  );

  return (
    <Stack
      component="section"
      aria-label="Individual requirement review workspace"
      aria-busy={isPending}
      spacing={3}
      sx={isPending ? requirementReviewStyles.processingWorkspace : undefined}
    >
      <Box>
        <Typography variant="h5" fontWeight={700}>
          Individual Requirement Review
        </Typography>
        <Typography variant="body2" color="text.secondary">
          AI-powered review across language, structure, verifiability, and certification.
        </Typography>
      </Box>

      <Paper variant="outlined" sx={requirementReviewStyles.sectionPaper}>
        <Stack spacing={2}>
          <Box sx={requirementReviewStyles.inputModeRow}>
            <ToggleButtonGroup
              size="small"
              value={inputMode}
              exclusive
              disabled={isPending}
              aria-label="Requirement source"
              onChange={(_, value: InputMode | null) => {
                if (value) {
                  setInputMode(value);
                  updateFormState({ inputMode: value });
                  if (value === 'paste') {
                    setUploadedFilename('');
                    updateFormState({ uploadedFilename: '' });
                  }
                }
              }}
            >
              <ToggleButton value="paste">Type / Paste</ToggleButton>
              <ToggleButton value="upload">Upload file</ToggleButton>
              <ToggleButton value="jama">From Jama</ToggleButton>
            </ToggleButtonGroup>
            <Button variant="outlined" color="inherit" disabled={isPending} onClick={handleClearAll}>
              Clear Review
            </Button>
          </Box>

          {inputMode === 'jama' ? (
            <JamaRequirementPicker
              state={jamaPicker}
              onStateChange={setJamaPicker}
              onRequirementSelected={handleJamaRequirementSelected}
              onSelectionCleared={handleJamaSelectionCleared}
              disabled={isPending}
            >
              <Box sx={requirementReviewStyles.levelField}>{requirementLevelField}</Box>
            </JamaRequirementPicker>
          ) : (
            <>
              <Grid container spacing={1.5}>
                <Grid size={{ xs: 12, md: 4 }}>
                  <TextField
                    size="small"
                    fullWidth
                    label="Requirement ID"
                    value={requirementId}
                    disabled={isPending}
                    onChange={(event) => {
                      const nextValue = event.target.value;
                      setRequirementId(nextValue);
                      updateFormState({ requirementId: nextValue });
                    }}
                    placeholder="REQ-1234"
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 3 }}>{requirementLevelField}</Grid>
              </Grid>

              <Box>
                <Typography variant="caption" color="text.secondary" sx={requirementReviewStyles.fieldLabel}>
                  Requirement Text
                </Typography>
                {inputMode === 'paste' ? (
                  <TextField
                    fullWidth
                    multiline
                    minRows={5}
                    value={text}
                    disabled={isPending}
                    onChange={(event) => handleTextChange(event.target.value)}
                    placeholder="The subsystem shall ..."
                  />
                ) : (
                  <FileUploadZone
                    accept=".txt,.pdf"
                    label="Upload a .pdf or .txt document containing the requirement"
                    onFileContent={handleFileContent}
                    filename={uploadedFilename}
                    onClear={handleClearFile}
                    disabled={isPending}
                  />
                )}
              </Box>
            </>
          )}

          {inputMode === 'upload' && uploadedFilename && text.trim() && (
            <TextField
              fullWidth
              multiline
              minRows={4}
              maxRows={12}
              value={text}
              disabled={isPending}
              InputProps={{ readOnly: true }}
              label="Extracted text (sent to AI)"
              size="small"
              helperText="This is the cleaned text extracted from your file."
            />
          )}

          {inputMode === 'jama' && text.trim() && (
            <TextField
              fullWidth
              multiline
              minRows={4}
              maxRows={12}
              value={text}
              disabled={isPending}
              onChange={(event) => handleTextChange(event.target.value)}
              label="Requirement text from Jama (sent to AI)"
              size="small"
              helperText="Pulled from Jama. You can edit before running the review."
            />
          )}

          <Box sx={requirementReviewStyles.actionRow}>
            <Button variant="contained" disabled={!canSubmit || isPending} onClick={submitReview}>
              Run AI review
            </Button>
            {isPending && (
              <Stack direction="row" spacing={1} alignItems="center" role="status">
                <CircularProgress size={20} aria-hidden="true"
                  sx={{ '@media (prefers-reduced-motion: reduce)': { animation: 'none' } }} />
                <Typography variant="body2" color="text.secondary">
                  AI review in progress...
                </Typography>
              </Stack>
            )}
          </Box>
        </Stack>
      </Paper>

      {isError && (
        <ErrorDisplay error={error} context="Requirement Review" onRetry={submitReview} />
      )}

      {/*
        A failed review has no score, no categories and no findings - show why it
        did not run instead of a result that would read as a clean pass.
      */}
      {activeResult && reviewFailed && (
        <Stack spacing={2} ref={resultRef}>
          <ReviewIncompleteNotice
            completion={activeResult.completion}
            onRetry={submitReview}
            isRetrying={isPending}
          />
        </Stack>
      )}

      {activeResult && !reviewFailed && (
        <Stack
          spacing={2}
          ref={resultRef}
          sx={isPending ? requirementReviewStyles.previousResult : undefined}
          {...lockPreviousResult}
        >
          <Box display="flex" justifyContent="flex-end">
            <Button variant="outlined" startIcon={<FileDownloadIcon />} onClick={handleExportPdf}>
              Export PDF
            </Button>
          </Box>
          <ReviewResultHero
            title="Requirement score"
            score={getReviewQualityScore(activeResult.category_results)}
            status={activeResult.overall}
            findings={activeResult.findings}
            reviewId={activeResult.review_id}
            durationMs={activeResult.duration_ms}
            metadata={[
              { label: 'Requirement ID', value: requirementId || 'Not provided' },
              { label: 'Level', value: requirementLevel },
            ]}
          />
          <Paper variant="outlined" sx={requirementReviewStyles.sectionPaper}>
            <Stack spacing={2}>
              <Box>
            <Typography variant="h6" fontWeight={800} gutterBottom>
              Category scoring
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Individual sub-category quality scoring helps you spot where the requirement is weakest.
            </Typography>
              </Box>
              <CategoryScoreGrid categories={activeResult.category_results} />
              <Divider />
              {activeResult.final_recommendation ? (
                <FinalRecommendationPanel
                  recommendation={activeResult.final_recommendation}
                  findings={activeResult.findings}
                  reviewId={activeResult.review_id}
                  onApplyDisposition={(reviewId, payload) => {
                    sessionStorage.setItem(DISPOSITION_SAVED_KEY, 'true');
                    applyDisposition({ reviewId, payload });
                  }}
                  isApplyingDisposition={isApplyingDisposition}
                  onApplyDecision={(reviewId, payload, options) => {
                    sessionStorage.setItem(DISPOSITION_SAVED_KEY, 'true');
                    resetJamaWrite();
                    applyDecision(
                      { reviewId, payload },
                      {
                        // The backend writes the text of the decision it just stored.
                        onSuccess: () => {
                          if (options?.writeToJama) writeToJama(reviewId);
                        },
                      }
                    );
                  }}
                  isApplyingDecision={isApplyingDecision}
                  jamaTarget={
                    reviewedJamaSource
                      ? {
                          itemId: reviewedJamaSource.itemId,
                          documentKey: reviewedJamaSource.documentKey,
                          webUrl: reviewedJamaSource.webUrl,
                        }
                      : null
                  }
                  jamaWrite={jamaWriteEntry?.jama_write ?? null}
                  isWritingToJama={isWritingToJama}
                  jamaWriteError={
                    jamaWriteMutationError
                      ? getApiErrorMessage(jamaWriteMutationError, 'Could not write to Jama.')
                      : null
                  }
                />
              ) : (
                <ReviewChangeSet
                  findings={activeResult.findings}
                  reviewId={activeResult.review_id}
                  onApplyDisposition={(reviewId, payload) => {
                    sessionStorage.setItem(DISPOSITION_SAVED_KEY, 'true');
                    applyDisposition({ reviewId, payload });
                  }}
                  isApplyingDisposition={isApplyingDisposition}
                />
              )}
            </Stack>
          </Paper>
        </Stack>
      )}
    </Stack>
  );
}
