import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, Outlet, useParams } from 'react-router';
import { RosterPage } from './list/RosterPage.tsx';
import { MessageText } from './MessageText.tsx';
import { pageHeading, participantsTabLinkLabel } from './messages.he.ts';

/**
 * Route element of the Monitoring tab. It states the synthetic-use restriction on every view and
 * reads the roster itself, so a revalidation of the experiment shell does not repeat the read.
 * Monitoring offers no control that creates, changes, cancels or edits anything (14.7).
 *
 * The roster page is mounted the first time the list is shown and then stays mounted, hidden
 * while a detail is open. Its data, and the scroll offset kept here, therefore survive a visit to
 * the detail, and returning to the list makes no new read. A deep link to a detail never mounts
 * the roster, so it does not load it.
 */
export function MonitoringLayout() {
  const { experimentId, participantId } = useParams();
  const onDetail = participantId !== undefined;
  const [listShown, setListShown] = useState(!onDetail);
  if (!onDetail && !listShown) {
    setListShown(true);
  }
  const scrollRef = useRef(0);

  useEffect(() => {
    if (onDetail) {
      return;
    }
    const remember = () => {
      scrollRef.current = window.scrollY;
    };
    window.addEventListener('scroll', remember, { passive: true });
    return () => {
      window.removeEventListener('scroll', remember);
    };
  }, [onDetail]);

  useLayoutEffect(() => {
    if (!onDetail && scrollRef.current > 0) {
      window.scrollTo(0, scrollRef.current);
    }
  }, [onDetail]);

  return (
    <Stack spacing={3}>
      <Typography variant="h2" component="h2">
        {pageHeading}
      </Typography>
      <Alert severity="warning">
        <MessageText messageClass="MC-20" />
      </Alert>
      {onDetail ? null : (
        <Button
          component={Link}
          to="../participants"
          variant="outlined"
          sx={{ alignSelf: 'flex-start' }}
        >
          {participantsTabLinkLabel}
        </Button>
      )}
      {experimentId && listShown ? (
        <div hidden={onDetail}>
          <RosterPage key={experimentId} experimentId={experimentId} />
        </div>
      ) : null}
      <Outlet />
    </Stack>
  );
}
