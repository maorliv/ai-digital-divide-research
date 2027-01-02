import Box from '@mui/material/Box';
import { ThemeProvider } from '@mui/material/styles';
import type { ReactNode } from 'react';
import { participantTheme } from '../../shared/theme/index.ts';

/**
 * The participant area: the participant presentation theme and one centered reading column.
 * Everything inside it, the hosted chat included, is laid out the same way in every condition.
 */
export function ParticipantLayout({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider theme={participantTheme}>
      <Box
        sx={{
          width: '100%',
          maxWidth: 800,
          minWidth: 0,
          mx: 'auto',
          overflowWrap: 'break-word',
          // Headings and regions that receive focus after a stage change are not controls.
          '& [data-stage-focus]:focus': { outline: 'none' },
        }}
      >
        {children}
      </Box>
    </ThemeProvider>
  );
}
