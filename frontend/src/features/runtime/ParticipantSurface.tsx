import Box from '@mui/material/Box';
import Paper from '@mui/material/Paper';
import { alpha } from '@mui/material/styles';
import type { ReactNode } from 'react';

/** The white surface of one part of an activity: task materials or the answer. */
export function ParticipantSurface({ children }: { children: ReactNode }) {
  return (
    <Paper variant="outlined" sx={{ p: { xs: 2, sm: 3 } }}>
      {children}
    </Paper>
  );
}

type Tone = 'primary' | 'success';

/**
 * The surface of a stage page (entry, start, finished, blocked). The optional icon is decoration
 * and carries no meaning that the text does not.
 */
export function StageCard({
  icon,
  tone = 'primary',
  children,
}: {
  icon?: ReactNode;
  tone?: Tone;
  children: ReactNode;
}) {
  return (
    <Paper
      variant="outlined"
      sx={{ p: { xs: 3, sm: 4 }, display: 'flex', flexDirection: 'column', gap: 3 }}
    >
      {icon ? (
        <Box
          aria-hidden
          sx={{
            width: 48,
            height: 48,
            borderRadius: '50%',
            display: 'grid',
            placeItems: 'center',
            color: `${tone}.main`,
            bgcolor: (theme) => alpha(theme.palette[tone].main, 0.1),
          }}
        >
          {icon}
        </Box>
      ) : null}
      {children}
    </Paper>
  );
}
