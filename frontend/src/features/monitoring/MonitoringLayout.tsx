import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, Navigate, Outlet, useParams, useSearchParams } from 'react-router';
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
  const [searchParams] = useSearchParams();
  const onDetail = participantId !== undefined;
  // `?participant=<id>` is the deep link other tabs use. It opens the detail and not the list.
  const linkedId = onDetail ? null : searchParams.get('participant');
  const onList = !onDetail && !linkedId;
  const [listShown, setListShown] = useState(onList);
  if (onList && !listShown) {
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

  // The pressed link leaves the page in both directions. Opening a detail moves focus to the page
  // heading, and returning moves it back to the row that was opened. The first view keeps focus.
  const headingRef = useRef<HTMLHeadingElement>(null);
  const lastFocusedRef = useRef<HTMLElement | null>(null);
  const shownRef = useRef(onDetail);
  useLayoutEffect(() => {
    if (shownRef.current === onDetail) {
      return;
    }
    shownRef.current = onDetail;
    if (onDetail) {
      window.scrollTo(0, 0);
      headingRef.current?.focus({ preventScroll: true });
      return;
    }
    (lastFocusedRef.current ?? headingRef.current)?.focus({ preventScroll: true });
    window.scrollTo(0, scrollRef.current);
  }, [onDetail]);

  if (linkedId) {
    return <Navigate to={`participants/${encodeURIComponent(linkedId)}`} replace />;
  }

  return (
    <Stack spacing={3}>
      <Typography variant="h2" component="h2" ref={headingRef} tabIndex={-1}>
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
        <div
          hidden={onDetail}
          onFocus={(event) => {
            lastFocusedRef.current = event.target;
          }}
        >
          <RosterPage key={experimentId} experimentId={experimentId} />
        </div>
      ) : null}
      <Outlet />
    </Stack>
  );
}
