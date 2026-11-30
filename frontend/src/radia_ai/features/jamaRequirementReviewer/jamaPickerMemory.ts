import type { JamaRequirementPickerState } from '@/radia_ai/features/jamaRequirementReviewer/components/JamaRequirementPicker';

export const EMPTY_JAMA_PICKER_STATE: JamaRequirementPickerState = {
  projectId: '',
  inputValue: '',
  selectedRequirement: null,
};

/**
 * The Jama search (project, typed name, picked requirement) lives in memory only: it survives
 * switching input tabs or pages within the app, but a browser refresh or a new tab starts empty.
 */
let jamaPickerMemory: JamaRequirementPickerState = EMPTY_JAMA_PICKER_STATE;

export function getJamaPickerMemory(): JamaRequirementPickerState {
  return jamaPickerMemory;
}

export function setJamaPickerMemory(state: JamaRequirementPickerState): void {
  jamaPickerMemory = state;
}

export function resetJamaPickerMemory(): void {
  jamaPickerMemory = EMPTY_JAMA_PICKER_STATE;
}
