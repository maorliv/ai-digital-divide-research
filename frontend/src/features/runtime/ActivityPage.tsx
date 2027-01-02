import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import { alpha } from '@mui/material/styles';
import Typography, { type TypographyProps } from '@mui/material/Typography';
import { useRef, useState } from 'react';
import { submitAnswer, type ActivityPayload, type SessionState } from './api/runtimeApi.ts';
import { AnswerEditor } from './AnswerEditor.tsx';
import { ChatHost } from './ChatHost.tsx';
import { ContentErrorBoundary } from './ContentErrorBoundary.tsx';
import { hasPresentation } from './contentPresentation.ts';
import { ParticipantSurface } from './ParticipantSurface.tsx';
import { TaskContentView } from './TaskContentView.tsx';
import { useDocumentTitle } from './useDocumentTitle.ts';
import {
  classifySubmissionFailure,
  runtimeCodeMessages,
  submissionFailureMessage,
} from './errorMessages.ts';
import { getOrCreateSubmissionKey, removeSubmissionKey } from './submissionKeys.ts';

interface ActivityPageProps {
  /** The content of the current activity only, from an applied start response. */
  activity: ActivityPayload;
  /** The state of the current activity from the last applied session state. */
  activityState: SessionState['activity_state'];
  /** The server confirmed the submission. */
  onConfirmed: () => void;
  /** The server refused the submission because its state moved on. */
  onSuperseded: (error: unknown) => void;
  /** Requests the content of this activity again, which resumes it. */
  onReload: () => void;
}

/** Research text shown as plain text: line breaks kept, never interpreted as HTML or Markdown. */
function PlainTextBlock({
  value,
  variant,
  sx,
}: {
  value: string;
  variant: TypographyProps['variant'];
  sx?: TypographyProps['sx'];
}) {
  return (
    <Typography
      variant={variant}
      component="div"
      dir="auto"
      sx={[
        { whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', maxWidth: '72ch' },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {value}
    </Typography>
  );
}

export function ActivityPage({
  activity,
  activityState,
  onConfirmed,
  onSuperseded,
  onReload,
}: ActivityPageProps) {
  const [answer, setAnswer] = useState('');
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  // The confirmed activity is no longer in progress, so the chat unmounts at once.
  const [confirmed, setConfirmed] = useState(false);
  const inFlight = useRef(false);
  const heading = `פעילות ${activity.position} מתוך ${activity.total}`;
  useDocumentTitle(heading);

  async function handleSubmit() {
    if (inFlight.current) {
      return;
    }
    inFlight.current = true;
    setPending(true);
    setFailure(null);
    const activityId = activity.activity_id;
    const key = getOrCreateSubmissionKey(activityId);
    try {
      await submitAnswer(activityId, key, answer);
      setConfirmed(true);
      removeSubmissionKey(activityId);
      onConfirmed();
    } catch (error) {
      if (classifySubmissionFailure(error) === 'superseded') {
        removeSubmissionKey(activityId);
        onSuperseded(error);
      } else {
        // The key is kept so that the retry stays idempotent.
        setFailure(error);
      }
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return (
    <Stack spacing={3}>
      <Typography variant="h1" component="h1" tabIndex={-1} data-stage-focus="">
        {heading}
      </Typography>
      <PlainTextBlock value={activity.instructions} variant="taskInstructions" />
      {activity.scenario && (
        <PlainTextBlock
          value={activity.scenario}
          variant="body1"
          sx={{
            borderInlineStart: (theme) => `3px solid ${alpha(theme.palette.primary.main, 0.3)}`,
            paddingInlineStart: 2,
          }}
        />
      )}
      {!hasPresentation(activity.content) ? (
        // A content type without a view is a content failure and is never shown as another type.
        <Alert severity="error">{runtimeCodeMessages.content_unavailable}</Alert>
      ) : (
        <>
          {/* Without its content the task cannot be answered, so the editor is withheld with it.
              The typed answer is kept in this component. */}
          <ContentErrorBoundary
            key={activity.activity_id}
            content={activity.content}
            onRetry={onReload}
          >
            <Stack spacing={3}>
              <TaskContentView content={activity.content} />
              <ParticipantSurface>
                <Stack spacing={2}>
                  <AnswerEditor value={answer} onChange={setAnswer} />
                  {failure !== null && (
                    <Alert severity="warning">{submissionFailureMessage(failure)}</Alert>
                  )}
                  <Button
                    variant="contained"
                    size="large"
                    onClick={handleSubmit}
                    disabled={pending}
                    startIcon={pending ? <CircularProgress size={16} color="inherit" /> : undefined}
                    sx={{ alignSelf: 'flex-start', minWidth: 144 }}
                  >
                    הגשה
                  </Button>
                </Stack>
              </ParticipantSurface>
            </Stack>
          </ContentErrorBoundary>
          {/* Appended after the shared controls, so the content and editor keep their order
              and width in every condition (10.3). */}
          <ChatHost activity={activity} activityState={confirmed ? 'completed' : activityState} />
        </>
      )}
    </Stack>
  );
}
