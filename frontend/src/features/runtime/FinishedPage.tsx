import CheckCircleOutlinedIcon from '@mui/icons-material/CheckCircleOutlined';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { StageCard } from './ParticipantSurface.tsx';
import { useDocumentTitle } from './useDocumentTitle.ts';

export const finishedMessage = 'השלמת את כל הפעילויות שהוקצו לך. תודה על השתתפותך.';

const finishedHeading = 'סיום';

/** Shown only for the `finished` stage, which the server derives from the persisted finish value. */
export function FinishedPage() {
  useDocumentTitle(finishedHeading);
  return (
    <StageCard icon={<CheckCircleOutlinedIcon />} tone="success">
      <Stack spacing={1.5}>
        <Typography variant="h1" component="h1" tabIndex={-1} data-stage-focus="">
          {finishedHeading}
        </Typography>
        <Typography variant="taskInstructions">{finishedMessage}</Typography>
      </Stack>
    </StageCard>
  );
}
