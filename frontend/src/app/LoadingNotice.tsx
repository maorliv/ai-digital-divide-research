import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import Typography from '@mui/material/Typography';

/**
 * A wait with one visible text, announced once as a status. The spinner is decoration only, so a
 * screen reader does not read the same wait twice. The text is the app's existing "טוען…".
 */
export function LoadingNotice() {
  return (
    <Box role="status" sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
      <CircularProgress size={20} aria-hidden />
      <Typography color="text.secondary">טוען…</Typography>
    </Box>
  );
}
