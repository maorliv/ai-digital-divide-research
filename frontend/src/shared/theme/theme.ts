import { createTheme } from '@mui/material/styles';
import type { CSSProperties } from 'react';

declare module '@mui/material/styles' {
  interface TypographyVariants {
    taskInstructions: CSSProperties;
  }
  interface TypographyVariantsOptions {
    taskInstructions?: CSSProperties;
  }
}

declare module '@mui/material/Typography' {
  interface TypographyPropsVariantOverrides {
    taskInstructions: true;
  }
}

// Visual tokens from .kiro/steering/ui-ux-guidelines.md. Features use these through the
// theme instead of hardcoding equivalent values.
export const colors = {
  primary: '#1E3A5F',
  accent: '#2563EB',
  background: '#F5F7FA',
  surface: '#FFFFFF',
} as const;

export const theme = createTheme({
  direction: 'rtl',
  palette: {
    mode: 'light',
    primary: { main: colors.primary },
    secondary: { main: colors.accent },
    background: { default: colors.background, paper: colors.surface },
    // Dark semantic variants keep text at 4.5:1 or more on white; the MUI defaults for
    // warning and info are below that.
    success: { main: '#2E7D32' },
    error: { main: '#C62828' },
    warning: { main: '#B45309' },
    info: { main: colors.accent },
  },
  shape: { borderRadius: 8 },
  spacing: 8,
  typography: {
    fontFamily: '"Heebo", "Arial", sans-serif',
    h1: { fontSize: '1.75rem', fontWeight: 700, lineHeight: 1.3 },
    h2: { fontSize: '1.375rem', fontWeight: 700, lineHeight: 1.35 },
    h3: { fontSize: '1.125rem', fontWeight: 500, lineHeight: 1.4 },
    body1: { fontSize: '1rem', lineHeight: 1.5 },
    body2: { fontSize: '0.875rem', lineHeight: 1.5 },
    button: { fontSize: '1rem', textTransform: 'none', fontWeight: 500 },
    taskInstructions: { fontSize: '1.125rem', lineHeight: 1.5 },
  },
  components: {
    MuiButton: { defaultProps: { disableElevation: true } },
    MuiTextField: { defaultProps: { variant: 'outlined' } },
    MuiInputBase: { styleOverrides: { root: { fontSize: '1rem' } } },
    MuiTypography: { defaultProps: { variantMapping: { taskInstructions: 'p' } } },
  },
});
