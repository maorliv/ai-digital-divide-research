import { alpha, createTheme } from '@mui/material/styles';
import { colors, theme } from './theme.ts';

// Presentation layer of the researcher area only. It extends the shared theme with the same
// tokens, so the participant area, which does not use it, does not change.

/** Boundary of inputs and toggle buttons. #757575 is 4.6:1 on white and 4.3:1 on the page. */
export const researcherInputBorder = theme.palette.grey[600];

/** Keyboard focus indicator. The accent is 5.2:1 on white and 4.8:1 on the page background. */
export const researcherFocusRing = `2px solid ${colors.accent}`;

/** Border of surfaces, derived from the primary token. Decorative: no meaning depends on it. */
export const researcherSurfaceBorder = alpha(colors.primary, 0.14);

/** The one elevation of researcher surfaces, derived from the primary token. */
export const researcherSurfaceShadow = `0 1px 2px ${alpha(colors.primary, 0.06)}, 0 4px 12px ${alpha(colors.primary, 0.04)}`;

/** Light tint of the primary token for table headers and nested areas. */
export const researcherTint = alpha(colors.primary, 0.04);

export const researcherTheme = createTheme(theme, {
  typography: {
    // The count figures of the monitoring summary cards.
    h4: { fontSize: '1.75rem', fontWeight: 700, lineHeight: 1.2 },
    subtitle1: { fontWeight: 500 },
  },
  components: {
    MuiButtonBase: {
      styleOverrides: {
        root: {
          '&.Mui-focusVisible': { outline: researcherFocusRing, outlineOffset: 2 },
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        // 40px targets, above the 24px minimum of WCAG 2.2 target size.
        root: { minHeight: 40, paddingInline: 16 },
        sizeSmall: { minHeight: 32, paddingInline: 12 },
      },
    },
    MuiLink: {
      defaultProps: { underline: 'always' },
      styleOverrides: {
        root: {
          fontWeight: 500,
          textUnderlineOffset: '0.2em',
          '&:focus-visible': { outline: researcherFocusRing, outlineOffset: 2, borderRadius: 2 },
        },
      },
    },
    MuiTabs: {
      styleOverrides: {
        root: { borderBottom: `1px solid ${researcherSurfaceBorder}` },
        indicator: { height: 3, borderRadius: '3px 3px 0 0' },
      },
    },
    MuiTab: {
      styleOverrides: {
        // The tab scroller clips anything outside the tab, so the ring sits inside it.
        root: {
          minHeight: 48,
          fontWeight: 500,
          color: theme.palette.text.secondary,
          '&.Mui-selected': { fontWeight: 700 },
          '&.Mui-focusVisible': { outlineOffset: -2 },
        },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: { backgroundColor: colors.surface },
        notchedOutline: { borderColor: researcherInputBorder },
      },
    },
    MuiToggleButton: {
      styleOverrides: {
        root: {
          borderColor: researcherInputBorder,
          color: theme.palette.text.primary,
          fontWeight: 500,
          backgroundColor: colors.surface,
          // The chosen option is filled, so it differs from the others by more than 3:1.
          '&.Mui-selected, &.Mui-selected:hover': {
            backgroundColor: colors.primary,
            color: theme.palette.primary.contrastText,
          },
          '&.Mui-focusVisible': { outlineOffset: -4, outlineColor: colors.accent },
          '&.Mui-selected.Mui-focusVisible': { outlineColor: colors.surface },
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        outlined: { borderColor: researcherSurfaceBorder, boxShadow: researcherSurfaceShadow },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        root: { borderColor: researcherSurfaceBorder },
        head: {
          fontWeight: 700,
          color: theme.palette.text.primary,
          backgroundColor: researcherTint,
          whiteSpace: 'nowrap',
        },
      },
    },
    MuiListItemButton: {
      styleOverrides: {
        root: { '&.Mui-focusVisible': { outlineOffset: -2 } },
      },
    },
    MuiChip: {
      styleOverrides: {
        // The height follows the text, so an enlarged label wraps instead of being clipped.
        root: { height: 'auto', minHeight: 32, paddingBlock: 2, maxWidth: '100%' },
        sizeSmall: { minHeight: 24 },
        // break-word, not anywhere: a table column must not shrink the label to one letter.
        label: { whiteSpace: 'normal', overflowWrap: 'break-word' },
        outlined: { borderColor: theme.palette.grey[500], backgroundColor: colors.surface },
      },
    },
    MuiDialog: {
      styleOverrides: {
        paper: { boxShadow: `0 12px 40px ${alpha(colors.primary, 0.2)}` },
      },
    },
    MuiDialogTitle: {
      styleOverrides: {
        root: { fontSize: '1.375rem', fontWeight: 700, lineHeight: 1.35 },
      },
    },
    MuiDialogActions: {
      styleOverrides: {
        // Actions wrap on a narrow screen instead of overflowing the dialog.
        root: {
          flexWrap: 'wrap',
          rowGap: 8,
          [theme.breakpoints.up('sm')]: { padding: '12px 24px 20px' },
        },
      },
    },
    MuiAlert: {
      styleOverrides: {
        message: { overflowWrap: 'anywhere' },
        // A retry action keeps its label on one line on a narrow screen.
        action: { whiteSpace: 'nowrap' },
      },
    },
  },
});
