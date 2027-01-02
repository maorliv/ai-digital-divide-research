import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { StageCard } from './ParticipantSurface.tsx';
import { useDocumentTitle } from './useDocumentTitle.ts';

export const blockedMessage = 'לא ניתן להמשיך בפעילויות כעת. יש לפנות לצוות המחקר.';

const blockedHeading = 'הפעילויות הופסקו';

/** A stopped path: a neutral message with no task content and no way to advance (A4). */
export function BlockedPage() {
  useDocumentTitle(blockedHeading);
  return (
    <StageCard icon={<InfoOutlinedIcon />}>
      <Stack spacing={1.5}>
        <Typography variant="h1" component="h1" tabIndex={-1} data-stage-focus="">
          {blockedHeading}
        </Typography>
        <Typography variant="taskInstructions">{blockedMessage}</Typography>
      </Stack>
    </StageCard>
  );
}
