import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useState } from 'react';
import { getErrorMessage } from '../../shared/api/index.ts';
import { ActivityPage } from './ActivityPage.tsx';
import { BlockedPage } from './BlockedPage.tsx';
import { EntryPage } from './EntryPage.tsx';
import { submissionSavedMessage } from './errorMessages.ts';
import { FinishedPage } from './FinishedPage.tsx';
import { useRuntimeSession } from './useRuntimeSession.ts';

interface Notice {
  text: string;
  severity: 'success' | 'info';
}

function Loading() {
  return (
    <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
      <CircularProgress size={24} aria-label="טוען" />
      <Typography>טוען…</Typography>
    </Stack>
  );
}

/** The participant flow: entry, activities in order, then the finished or blocked stage. */
export function ParticipantRuntimePage() {
  const runtime = useRuntimeSession();
  const [notice, setNotice] = useState<Notice | null>(null);
  // The activity the participant just left. If the following session read fails, its stale
  // view must not come back as editable.
  const [leftActivityId, setLeftActivityId] = useState<string | null>(null);
  const { session, activity, error, reading, starting } = runtime;

  function leave(activityId: string, next: Notice) {
    setLeftActivityId(activityId);
    setNotice(next);
  }

  function handleContinue() {
    setNotice(null);
    runtime.start();
  }

  const noticeAlert = notice && <Alert severity={notice.severity}>{notice.text}</Alert>;
  const errorAlert = error !== null && <Alert severity="error">{getErrorMessage(error)}</Alert>;

  if (session === null) {
    if (reading) {
      return <Loading />;
    }
    return (
      <Stack spacing={3}>
        {noticeAlert}
        <EntryPage
          onEntered={(entered) => {
            setNotice(null);
            // After a refused credential the session may still be on the left activity, which
            // must become editable again.
            setLeftActivityId(null);
            runtime.applyEntry(entered);
          }}
        />
      </Stack>
    );
  }

  let body;
  if (reading) {
    body = <Loading />;
  } else if (session.stage === 'finished') {
    body = <FinishedPage />;
  } else if (session.stage === 'blocked') {
    body = <BlockedPage />;
  } else if (activity !== null && activity.activity_id === leftActivityId) {
    body = (
      <>
        {errorAlert}
        <Button
          variant="outlined"
          onClick={runtime.confirmSubmission}
          sx={{ alignSelf: 'flex-start' }}
        >
          ניסיון חוזר
        </Button>
      </>
    );
  } else if (activity !== null) {
    body = (
      <ActivityPage
        key={activity.activity_id}
        activity={activity}
        activityState={session.activity_state ?? null}
        onConfirmed={() => {
          leave(activity.activity_id, { text: submissionSavedMessage, severity: 'success' });
          runtime.confirmSubmission();
        }}
        onSuperseded={(refusal) => {
          leave(activity.activity_id, { text: getErrorMessage(refusal), severity: 'info' });
          runtime.resync(refusal);
        }}
        onReload={runtime.start}
      />
    );
  } else if (starting) {
    body = <Loading />;
  } else {
    // The next activity never starts by itself: `ready_to_start` waits for this button. An
    // `in_progress` activity whose content could not be loaded is resumed with it.
    const label =
      session.stage === 'in_progress'
        ? 'המשך'
        : session.position && session.position > 1
          ? 'המשך לפעילות הבאה'
          : 'התחלה';
    body = (
      <>
        {errorAlert}
        <Button variant="contained" onClick={handleContinue} sx={{ alignSelf: 'flex-start' }}>
          {label}
        </Button>
      </>
    );
  }

  return (
    <Stack spacing={3}>
      {noticeAlert}
      {body}
    </Stack>
  );
}
