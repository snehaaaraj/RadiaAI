import type { SxProps, Theme } from '@mui/material/styles';
import radiaLogo from '@/assets/radia-circle-white background.png?inline';

const processingCursor = `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="34" height="34" viewBox="0 0 40 40"><circle cx="20" cy="20" r="18" fill="white" stroke="#cbd5e1" stroke-width="2"/><image href="${radiaLogo}" x="8" y="8" width="24" height="24"/></svg>`,
)}") 17 17, progress`;

export const requirementReviewStyles = {
  processingWorkspace: {
    '@media (hover: hover) and (pointer: fine)': {
      '&, & *': {
        cursor: `${processingCursor} !important`,
      },
    },
  } satisfies SxProps<Theme>,
  previousResult: {
    opacity: 0.6,
  } satisfies SxProps<Theme>,
  sectionPaper: {
    p: 2.5,
  } satisfies SxProps<Theme>,
  fieldLabel: {
    display: 'block',
    mb: 0.75,
  } satisfies SxProps<Theme>,
  inputModeRow: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 1,
    flexWrap: 'wrap',
  } satisfies SxProps<Theme>,
  levelField: {
    width: { xs: '100%', md: 'calc(100% * 5 / 12)' },
  } satisfies SxProps<Theme>,
  uploadAlert: {
    py: 0.5,
  } satisfies SxProps<Theme>,
  actionRow: {
    display: 'flex',
    gap: 1,
    flexWrap: 'wrap',
  } satisfies SxProps<Theme>,
};
