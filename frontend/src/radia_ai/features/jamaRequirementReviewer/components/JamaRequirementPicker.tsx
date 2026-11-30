import { useEffect, useMemo, useState, type ReactNode } from 'react';
import Alert from '@mui/material/Alert';
import Autocomplete from '@mui/material/Autocomplete';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Link from '@mui/material/Link';
import MenuItem from '@mui/material/MenuItem';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import {
  JAMA_LINK_REQUIRED_CODES,
  jamaErrorCode,
  useJamaProjects,
  useJamaRequirement,
  useJamaRequirementSearch,
} from '@/radia_ai/features/jamaRequirementReviewer/hooks/useJama';
import type { JamaRequirement, JamaRequirementSummary } from '@/types/api';
import { useNavigationGuardContext } from '@/context/useNavigationGuardContext';
import { ROUTES } from '@/utils/constants';
import { SETTINGS_SECTION_IDS } from '@/utils/settingsSections';

interface JamaRequirementPickerProps {
  onRequirementSelected: (requirement: JamaRequirement) => void;
  /** Called when the user clears the selected requirement from the search field. */
  onSelectionCleared?: () => void;
  state: JamaRequirementPickerState;
  onStateChange: (state: JamaRequirementPickerState) => void;
  disabled?: boolean;
  /** Fields rendered between the project filter and the requirement search. */
  children?: ReactNode;
}

export interface JamaRequirementPickerState {
  projectId: number | '';
  inputValue: string;
  selectedRequirement: JamaRequirementSummary | null;
}

function summaryLabel(summary: JamaRequirementSummary): string {
  const key = summary.document_key ?? `#${summary.id}`;
  return summary.name ? `${key} — ${summary.name}` : key;
}

export function JamaRequirementPicker({
  onRequirementSelected,
  onSelectionCleared,
  state,
  onStateChange,
  disabled = false,
  children,
}: JamaRequirementPickerProps) {
  const { projectId, inputValue, selectedRequirement } = state;
  const [debouncedQuery, setDebouncedQuery] = useState(inputValue.trim());
  const { guardedNavigate } = useNavigationGuardContext();

  const projectsQuery = useJamaProjects();

  // Debounce the free-text query so we don't call Jama on every keystroke.
  useEffect(() => {
    const handle = setTimeout(() => setDebouncedQuery(inputValue.trim()), 350);
    return () => clearTimeout(handle);
  }, [inputValue]);

  const searchEnabled = !disabled && (projectId !== '' || debouncedQuery.length >= 2);
  const searchQuery = useJamaRequirementSearch({
    projectId: projectId === '' ? undefined : projectId,
    contains: debouncedQuery || undefined,
    enabled: searchEnabled,
  });

  const requirementQuery = useJamaRequirement(selectedRequirement?.id ?? null);

  // When a full requirement finishes loading, hand it up to the parent form.
  useEffect(() => {
    if (requirementQuery.data && requirementQuery.data.id === selectedRequirement?.id) {
      if (requirementQuery.data.project_id != null && requirementQuery.data.project_id !== projectId) {
        onStateChange({ ...state, projectId: requirementQuery.data.project_id });
      }
      onRequirementSelected(requirementQuery.data);
    }
    // Only sync on load; later manual project-filter changes must remain editable.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requirementQuery.data]);

  const options = useMemo(
    () => searchQuery.data?.results ?? [],
    [searchQuery.data]
  );

  const projectsErrorCode = jamaErrorCode(projectsQuery.error);
  const notConfigured = projectsErrorCode === 'JAMA_NOT_CONFIGURED';
  const linkRequired = projectsErrorCode !== undefined && JAMA_LINK_REQUIRED_CODES.has(projectsErrorCode);
  const searchError = searchQuery.isError && !notConfigured && !linkRequired;

  if (notConfigured) {
    return (
      <Alert severity="info" variant="outlined">
        Jama is not connected. Ask an administrator to configure Jama on the server
        (JAMA_BASE_URL and account linking) to browse requirements here.
      </Alert>
    );
  }

  if (linkRequired) {
    return (
      <Alert
        severity="info"
        variant="outlined"
        action={
          <Button
            color="inherit"
            size="small"
            onClick={() =>
              guardedNavigate(`${ROUTES.SETTINGS}#${SETTINGS_SECTION_IDS.JAMA_ACCOUNT}`)
            }
          >
            Link Jama
          </Button>
        }
      >
        {projectsErrorCode === 'JAMA_CREDENTIALS_INVALID'
          ? 'Your linked Jama credentials can no longer be used. Re-link your Jama account to browse requirements.'
          : 'Link your Jama account to browse requirements. You will only see projects you can access in Jama.'}
      </Alert>
    );
  }

  return (
    <Stack spacing={1.5}>
      <TextField
        select
        size="small"
        fullWidth
        label="Jama project"
        value={projectId === '' ? '' : String(projectId)}
        onChange={(event) => {
          const value = event.target.value;
          onStateChange({ ...state, projectId: value === '' ? '' : Number(value) });
        }}
        disabled={disabled || projectsQuery.isLoading}
        helperText={
          projectsQuery.isError && !notConfigured
            ? 'Could not load projects from Jama.'
            : 'Optional — narrows the requirement search to one project.'
        }
      >
        <MenuItem value="">All projects</MenuItem>
        {(projectsQuery.data?.projects ?? []).map((project) => (
          <MenuItem key={project.id} value={String(project.id)}>
            {project.name}
            {project.project_key ? ` (${project.project_key})` : ''}
          </MenuItem>
        ))}
      </TextField>

      {children}

      <Autocomplete<JamaRequirementSummary>
        fullWidth
        size="small"
        autoHighlight
        disabled={disabled}
        value={selectedRequirement}
        inputValue={inputValue}
        options={options}
        loading={searchQuery.isFetching}
        filterOptions={(x) => x}
        getOptionLabel={summaryLabel}
        isOptionEqualToValue={(option, value) => option.id === value.id}
        noOptionsText={
          debouncedQuery.length < 2 && projectId === ''
            ? 'Type at least 2 characters or pick a project'
            : 'No matching requirements'
        }
        onInputChange={(_, value, reason) => {
          if (reason === 'input') onStateChange({ ...state, inputValue: value });
        }}
        onChange={(_, value) => {
          onStateChange({
            ...state,
            projectId: value?.project_id ?? projectId,
            selectedRequirement: value,
            inputValue: value ? summaryLabel(value) : '',
          });
          if (!value && selectedRequirement) onSelectionCleared?.();
        }}
        renderInput={(params) => (
          <TextField
            {...params}
            label="Requirement ID"
            placeholder="Search Jama requirements by ID or title (e.g. WR-ACR-14, braking)"
            helperText="Pick a match to pull its title, description and rationale from Jama."
            InputProps={{
              ...params.InputProps,
              endAdornment: (
                <>
                  {searchQuery.isFetching ? <CircularProgress color="inherit" size={16} /> : null}
                  {params.InputProps.endAdornment}
                </>
              ),
            }}
          />
        )}
        renderOption={(props, option) => (
          <Box component="li" {...props} key={option.id}>
            <Stack>
              <Typography variant="body2" fontWeight={600}>
                {option.document_key ?? `#${option.id}`}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {option.name || 'Untitled requirement'}
              </Typography>
            </Stack>
          </Box>
        )}
      />

      {searchError && (
        <Alert severity="warning" variant="outlined">
          Could not search Jama requirements. Please try again.
        </Alert>
      )}

      {requirementQuery.isLoading && (
        <Stack direction="row" spacing={1} alignItems="center">
          <CircularProgress size={16} />
          <Typography variant="caption" color="text.secondary">
            Loading requirement from Jama…
          </Typography>
        </Stack>
      )}

      {requirementQuery.isError && (
        <Alert severity="warning" variant="outlined">
          {jamaErrorCode(requirementQuery.error) === 'JAMA_PERMISSION_DENIED'
            ? 'Your Jama account does not have access to this requirement.'
            : 'Could not read the selected requirement from Jama.'}
        </Alert>
      )}

      {requirementQuery.data && (
        <Typography variant="caption" color="text.secondary">
          Loaded {requirementQuery.data.document_key ?? `#${requirementQuery.data.id}`}
          {requirementQuery.data.web_url ? (
            <>
              {' — '}
              <Link href={requirementQuery.data.web_url} target="_blank" rel="noreferrer">
                open in Jama
              </Link>
            </>
          ) : null}
        </Typography>
      )}
    </Stack>
  );
}
