import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

export const finishedMessage = 'השלמת את כל הפעילויות שהוקצו לך. תודה על השתתפותך.';

/** Shown only for the `finished` stage, which the server derives from the persisted finish value. */
export function FinishedPage() {
  return (
    <Stack spacing={2}>
      <Typography variant="h1" component="h1">
        סיום
      </Typography>
      <Typography>{finishedMessage}</Typography>
    </Stack>
  );
}
