import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { Link, useParams } from 'react-router';
import { RosterPage } from './list/RosterPage.tsx';
import { MessageText } from './MessageText.tsx';
import { pageHeading, participantsTabLinkLabel } from './messages.he.ts';

/**
 * Route element of the Monitoring tab. It states the synthetic-use restriction on every view and
 * reads the roster itself, so a revalidation of the experiment shell does not repeat the read.
 * Monitoring offers no control that creates, changes, cancels or edits anything (14.7).
 */
export function MonitoringLayout() {
  const { experimentId } = useParams();
  return (
    <Stack spacing={3}>
      <Typography variant="h2" component="h2">
        {pageHeading}
      </Typography>
      <Alert severity="warning">
        <MessageText messageClass="MC-20" />
      </Alert>
      <Button
        component={Link}
        to="../participants"
        variant="outlined"
        sx={{ alignSelf: 'flex-start' }}
      >
        {participantsTabLinkLabel}
      </Button>
      {experimentId ? <RosterPage key={experimentId} experimentId={experimentId} /> : null}
    </Stack>
  );
}
