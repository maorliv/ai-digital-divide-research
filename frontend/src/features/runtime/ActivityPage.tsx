import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography, { type TypographyProps } from '@mui/material/Typography';
import { useRef, useState } from 'react';
import { submitAnswer, type ActivityPayload, type SessionState } from './api/runtimeApi.ts';
import { AnswerEditor } from './AnswerEditor.tsx';
import { ChatHost } from './ChatHost.tsx';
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
}

/** Research text shown as plain text: line breaks kept, never interpreted as HTML or Markdown. */
function PlainTextBlock({
  value,
  variant,
}: {
  value: string;
  variant: TypographyProps['variant'];
}) {
  return (
    <Typography variant={variant} component="div" dir="auto" sx={{ whiteSpace: 'pre-wrap' }}>
      {value}
    </Typography>
  );
}

/** The source materials of a `plain_text` variant; undefined for a type without a view here. */
function plainTextSource(content: ActivityPayload['content']): string | null | undefined {
  if (content.task_type !== 'plain_text') {
    return undefined;
  }
  const source = (content as { source_materials?: unknown }).source_materials;
  return typeof source === 'string' && source !== '' ? source : null;
}

export function ActivityPage({
  activity,
  activityState,
  onConfirmed,
  onSuperseded,
}: ActivityPageProps) {
  const [answer, setAnswer] = useState('');
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  // The confirmed activity is no longer in progress, so the chat unmounts at once.
  const [confirmed, setConfirmed] = useState(false);
  const inFlight = useRef(false);
  const source = plainTextSource(activity.content);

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
      <Typography variant="h1" component="h1">
        {`פעילות ${activity.position} מתוך ${activity.total}`}
      </Typography>
      <PlainTextBlock value={activity.instructions} variant="taskInstructions" />
      {activity.scenario && <PlainTextBlock value={activity.scenario} variant="body1" />}
      {source === undefined ? (
        // A content type without a view is a content failure and is never shown as another type.
        <Alert severity="error">{runtimeCodeMessages.content_unavailable}</Alert>
      ) : (
        <>
          {source !== null && <PlainTextBlock value={source} variant="body1" />}
          <AnswerEditor value={answer} onChange={setAnswer} />
          {failure !== null && (
            <Alert severity="warning">{submissionFailureMessage(failure)}</Alert>
          )}
          <Button
            variant="contained"
            onClick={handleSubmit}
            disabled={pending}
            startIcon={pending ? <CircularProgress size={16} color="inherit" /> : undefined}
            sx={{ alignSelf: 'flex-start' }}
          >
            הגשה
          </Button>
          {/* Appended after the shared controls, so the content and editor keep their order
              and width in every condition (10.3). */}
          <ChatHost activity={activity} activityState={confirmed ? 'completed' : activityState} />
        </>
      )}
    </Stack>
  );
}
