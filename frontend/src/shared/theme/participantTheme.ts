import { alpha, createTheme } from '@mui/material/styles';
import { colors, theme } from './theme.ts';

// Presentation layer of the participant area only. It extends the shared theme with the same
// tokens, so researcher screens, which use the shared theme directly, do not change.

/** Boundary of text inputs. #757575 is 4.6:1 on white and 4.3:1 on the page background. */
export const participantInputBorder = theme.palette.grey[600];

/** Keyboard focus indicator. The accent is 5.2:1 on white and 4.8:1 on the page background. */
export const participantFocusRing = `2px solid ${colors.accent}`;

/** The one elevation of participant surfaces, derived from the primary token. */
export const participantSurfaceShadow = `0 1px 2px ${alpha(colors.primary, 0.06)}, 0 4px 12px ${alpha(colors.primary, 0.04)}`;

export const participantTheme = createTheme(theme, {
  components: {
    MuiButtonBase: {
      styleOverrides: {
        root: {
          '&.Mui-focusVisible': { outline: participantFocusRing, outlineOffset: 2 },
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        // 44px targets, above the 24px minimum of WCAG 2.2 target size.
        root: { minHeight: 44, paddingInline: 20 },
        sizeSmall: { minHeight: 36, paddingInline: 12 },
      },
    },
    MuiTab: {
      styleOverrides: {
        // The tab scroller clips anything outside the tab, so the ring sits inside it.
        root: { minHeight: 48, fontWeight: 500, '&.Mui-focusVisible': { outlineOffset: -2 } },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: { backgroundColor: colors.surface },
        notchedOutline: { borderColor: participantInputBorder },
      },
    },
    MuiPaper: {
      styleOverrides: {
        outlined: { borderColor: alpha(colors.primary, 0.14), boxShadow: participantSurfaceShadow },
      },
    },
    MuiDialog: {
      styleOverrides: {
        paper: { boxShadow: `0 12px 40px ${alpha(colors.primary, 0.2)}` },
      },
    },
    MuiAlert: {
      styleOverrides: {
        message: { overflowWrap: 'anywhere' },
      },
    },
  },
});
