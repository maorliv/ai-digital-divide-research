import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import { useEffect, useRef, useState, type ReactNode, type RefObject } from 'react';
import { getErrorMessage } from '../../shared/api/index.ts';
import { LoadingStatus } from '../../shared/components/index.ts';
import { ActivityPage } from './ActivityPage.tsx';
import { BlockedPage } from './BlockedPage.tsx';
import { EntryPage } from './EntryPage.tsx';
import { submissionSavedMessage } from './errorMessages.ts';
import { FinishedPage } from './FinishedPage.tsx';
import { ParticipantLayout } from './ParticipantLayout.tsx';
import { StageCard } from './ParticipantSurface.tsx';
import { useRuntimeSession } from './useRuntimeSession.ts';

interface Notice {
  text: string;
  severity: 'success' | 'info';
}

function Loading() {
  return (
    <Box sx={{ py: 4, display: 'flex', justifyContent: 'center' }}>
      <LoadingStatus label="טוען…" />
    </Box>
  );
}

/**
 * Moves keyboard focus to the new stage's heading, or to the stage itself where it has none,
 * after the stage changes. It never focuses a control, so no key press can carry over into a
 * start or a submission, and it does nothing on the first view or while loading.
 */
function useStageFocus(stageKey: string, container: RefObject<HTMLElement | null>) {
  const previous = useRef<string | null>(null);
  useEffect(() => {
    const before = previous.current;
    previous.current = stageKey;
    if (before === null || before === stageKey || stageKey === 'loading') {
      return;
    }
    container.current?.querySelector<HTMLElement>('[data-stage-focus]')?.focus();
  }, [stageKey, container]);
}

/** The participant flow: entry, activities in order, then the finished or blocked stage. */
export function ParticipantRuntimePage() {
  return (
    <ParticipantLayout>
      <ParticipantFlow />
    </ParticipantLayout>
  );
}

function ParticipantFlow() {
  const runtime = useRuntimeSession();
  const [notice, setNotice] = useState<Notice | null>(null);
  // The activity the participant just left. If the following session read fails, its stale
  // view must not come back as editable.
  const [leftActivityId, setLeftActivityId] = useState<string | null>(null);
  const { session, activity, error, reading, starting } = runtime;
  const container = useRef<HTMLDivElement>(null);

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

  let stageKey: string;
  let showNotice = true;
  let body: ReactNode;
  if (session === null) {
    if (reading) {
      stageKey = 'loading';
      showNotice = false;
      body = <Loading />;
    } else {
      stageKey = 'entry';
      body = (
        <EntryPage
          onEntered={(entered) => {
            setNotice(null);
            // After a refused credential the session may still be on the left activity, which
            // must become editable again.
            setLeftActivityId(null);
            runtime.applyEntry(entered);
          }}
        />
      );
    }
  } else if (reading) {
    stageKey = 'loading';
    body = <Loading />;
  } else if (session.stage === 'finished') {
    stageKey = 'finished';
    body = <FinishedPage />;
  } else if (session.stage === 'blocked') {
    stageKey = 'blocked';
    body = <BlockedPage />;
  } else if (activity !== null && activity.activity_id === leftActivityId) {
    stageKey = 'retry';
    body = (
      <StageCard>
        {errorAlert}
        <Button
          variant="outlined"
          size="large"
          onClick={runtime.confirmSubmission}
          sx={{ alignSelf: 'flex-start' }}
        >
          ניסיון חוזר
        </Button>
      </StageCard>
    );
  } else if (activity !== null) {
    stageKey = `activity:${activity.activity_id}`;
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
    stageKey = 'loading';
    body = <Loading />;
  } else {
    stageKey = 'ready';
    // The next activity never starts by itself: `ready_to_start` waits for this button. An
    // `in_progress` activity whose content could not be loaded is resumed with it.
    const label =
      session.stage === 'in_progress'
        ? 'המשך'
        : session.position && session.position > 1
          ? 'המשך לפעילות הבאה'
          : 'התחלה';
    body = (
      <StageCard icon={<AssignmentOutlinedIcon />}>
        {errorAlert}
        <Button variant="contained" size="large" fullWidth onClick={handleContinue}>
          {label}
        </Button>
      </StageCard>
    );
  }

  useStageFocus(stageKey, container);
  // A stage without a heading of its own is focused as a whole, with its notice.
  const focusWhole = stageKey === 'ready' || stageKey === 'retry';
  const narrow = !stageKey.startsWith('activity:');

  return (
    <Box ref={container}>
      <Stack
        spacing={3}
        tabIndex={focusWhole ? -1 : undefined}
        data-stage-focus={focusWhole ? '' : undefined}
        sx={narrow ? { maxWidth: 560, mx: 'auto' } : undefined}
      >
        {showNotice && noticeAlert}
        {body}
      </Stack>
    </Box>
  );
}
