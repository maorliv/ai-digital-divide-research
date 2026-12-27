import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

export const blockedMessage = 'לא ניתן להמשיך בפעילויות כעת. יש לפנות לצוות המחקר.';

/** A stopped path: a neutral message with no task content and no way to advance (A4). */
export function BlockedPage() {
  return (
    <Stack spacing={2}>
      <Typography variant="h1" component="h1">
        הפעילויות הופסקו
      </Typography>
      <Typography>{blockedMessage}</Typography>
    </Stack>
  );
}
