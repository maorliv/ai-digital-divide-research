import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useEffect, useRef, useState } from 'react';
import type {
  HistoryMessage,
  Occurrence,
  OccurrenceHistory,
  ParticipantHistory as ParticipantHistoryData,
} from '../api/monitoringApi.ts';
import { useParticipantHistory } from '../hooks/useParticipantHistory.ts';
import { MessageText } from '../MessageText.tsx';
import { readAtText, retryLabel, type CatalogClass } from '../messages.he.ts';
import { activityTitle, permissionLabel, permissionValues } from '../messages.detail.he.ts';
import {
  createdAtLabel,
  historyHeading,
  historyLoadingText,
  messageCountText,
  messagesRegionLabel,
  noOccurrencesText,
  recordedMessagesLabel,
  senderLabels,
  sequenceLabel,
  showMoreText,
  unmatchedMessagesHeading,
  unmatchedMessagesNote,
} from '../messages.history.he.ts';
import { occurrenceTitle } from '../model/detailModel.ts';
import { formatPreciseTime, formatReadTime } from '../model/formatTime.ts';
import { PlainText } from './PlainText.tsx';

/** Turns beyond the first block render on request, so a long conversation does not block the page. */
export const MESSAGE_BLOCK = 20;

/** A message about a read that did not succeed, always with a way to read again. */
function RetryNotice({
  messageClass,
  onRetry,
}: {
  messageClass: CatalogClass;
  onRetry: () => void;
}) {
  return (
    <Stack spacing={1} sx={{ alignItems: 'flex-start' }}>
      <MessageText messageClass={messageClass} />
      <Button variant="outlined" onClick={onRetry}>
        {retryLabel}
      </Button>
    </Stack>
  );
}

/**
 * A failed source that no occurrence of the response states by itself: with no occurrence the
 * list is empty, and without the plan or progress it can be partial.
 */
function readProblem(history: ParticipantHistoryData): CatalogClass | null {
  const failed = new Set(
    history.sources.filter((s) => s.status === 'unavailable').map((s) => s.source),
  );
  const empty = !history.occurrences?.length;
  if (empty && failed.has('interactions')) {
    return 'MC-2';
  }
  return failed.has('plan') || failed.has('progress') || (empty && failed.size > 0)
    ? 'MC-13'
    : null;
}

function MessageView({
  message,
  qualifier,
}: {
  message: HistoryMessage;
  /** The read time that qualifies a missing-response statement about the last message (16.15). */
  qualifier: string | null;
}) {
  const created = formatPreciseTime(message.created_at);
  return (
    <Stack spacing={0.5} data-message-sender={message.sender} data-sequence={message.sequence}>
      <Typography variant="body2" color="text.secondary">
        <Box component="span" sx={{ fontWeight: 700, color: 'text.primary' }}>
          {senderLabels[message.sender]}
        </Box>{' '}
        · {sequenceLabel}: <bdi>{message.sequence}</bdi> · {createdAtLabel}:{' '}
        <bdi title={`UTC ${created.utc}`}>{created.text}</bdi>
      </Typography>
      <PlainText text={message.content} label={messagesRegionLabel} />
      {message.unanswered ? (
        <Stack spacing={0.25} data-unanswered>
          <MessageText messageClass="MC-1" variant="body2" />
          {qualifier ? <Typography variant="body2">{readAtText(qualifier)}</Typography> : null}
        </Stack>
      ) : null}
    </Stack>
  );
}

function OccurrenceMessages({ group, qualifier }: { group: OccurrenceHistory; qualifier: string }) {
  const [visible, setVisible] = useState(MESSAGE_BLOCK);
  const shown = group.messages.slice(0, visible);
  const remaining = group.messages.length - shown.length;
  const last = group.messages.length - 1;
  return (
    <Stack spacing={2}>
      {shown.map((message, index) => (
        <MessageView
          key={message.interaction_id}
          message={message}
          qualifier={index === last ? qualifier : null}
        />
      ))}
      {remaining > 0 ? (
        <Button
          variant="outlined"
          sx={{ alignSelf: 'flex-start' }}
          onClick={() => setVisible((count) => count + MESSAGE_BLOCK)}
        >
          {showMoreText(remaining)}
        </Button>
      ) : null}
    </Stack>
  );
}

function OccurrenceHistoryView({
  group,
  planned,
  qualifier,
  onRetry,
}: {
  group: OccurrenceHistory;
  planned: Occurrence | undefined;
  qualifier: string;
  onRetry: () => void;
}) {
  const title = planned ? occurrenceTitle(planned) : activityTitle(group.position, null);
  return (
    <Paper
      variant="outlined"
      component="section"
      aria-label={title}
      data-activity-id={group.activity_id}
      data-history-class={group.message_class}
      sx={{ p: { xs: 2, sm: 3 }, display: 'flex', flexDirection: 'column', gap: 1 }}
    >
      <Typography variant="h4" component="h4" sx={{ fontSize: '1.125rem' }}>
        {title}
      </Typography>
      {/* Permission and recorded use are separate facts and neither implies the other (7.5). */}
      <Typography variant="body2" data-permission={planned?.permission.status ?? 'unavailable'}>
        {permissionLabel}: {permissionValues[planned?.permission.status ?? 'unavailable']}
      </Typography>
      {group.message_count !== null && group.message_count !== undefined ? (
        <Typography variant="body2">
          {recordedMessagesLabel}: <bdi>{messageCountText(group.message_count)}</bdi>
        </Typography>
      ) : null}
      {group.message_class === 'MC-21' ? (
        <OccurrenceMessages group={group} qualifier={qualifier} />
      ) : group.message_class === 'MC-2' ? (
        <RetryNotice messageClass="MC-2" onRetry={onRetry} />
      ) : group.reason === 'link_check_unavailable' ? (
        // The conversation was withheld because a read failed, so reading again can help.
        <RetryNotice messageClass="MC-4" onRetry={onRetry} />
      ) : (
        <MessageText messageClass={group.message_class} />
      )}
    </Paper>
  );
}

function HistoryBody({
  history,
  occurrences,
  onRetry,
}: {
  history: ParticipantHistoryData;
  occurrences: readonly Occurrence[];
  onRetry: () => void;
}) {
  const qualifier = formatReadTime(history.snapshot.read_marker);
  const planned = new Map(occurrences.map((occurrence) => [occurrence.activity_id, occurrence]));
  if (!history.participant_verified || history.occurrences === null || !history.occurrences) {
    return <RetryNotice messageClass="MC-4" onRetry={onRetry} />;
  }
  const problem = readProblem(history);
  return (
    <Stack spacing={3}>
      {problem ? <RetryNotice messageClass={problem} onRetry={onRetry} /> : null}
      {!problem && history.occurrences.length === 0 ? (
        <Typography>{noOccurrencesText}</Typography>
      ) : null}
      {history.occurrences.map((group) => (
        <OccurrenceHistoryView
          key={group.activity_id}
          group={group}
          planned={planned.get(group.activity_id)}
          qualifier={qualifier}
          onRetry={onRetry}
        />
      ))}
      {history.unmatched_messages.length > 0 ? (
        <Stack spacing={1} component="section" aria-label={unmatchedMessagesHeading}>
          <Typography variant="h4" component="h4" sx={{ fontSize: '1.125rem' }}>
            {unmatchedMessagesHeading}
          </Typography>
          <MessageText messageClass="MC-24" variant="body2" />
          <Typography variant="body2">{unmatchedMessagesNote}</Typography>
          {history.unmatched_messages.map((message) => (
            <Typography
              key={`${message.sequence}-${message.created_at}`}
              variant="body2"
              data-unmatched-message
            >
              {senderLabels[message.sender]} · {sequenceLabel}: <bdi>{message.sequence}</bdi> ·{' '}
              {createdAtLabel}: <bdi>{formatPreciseTime(message.created_at).text}</bdi>
            </Typography>
          ))}
        </Stack>
      ) : null}
    </Stack>
  );
}

/**
 * The recorded conversation history of one participant, grouped by planned occurrence. It is
 * mounted only after the detail returned the full scope and is its own load: a failure shows its
 * message here and leaves the detail intact. Messages are plain text, never reordered or edited.
 */
export function ParticipantHistory({
  experimentId,
  participantId,
  occurrences,
  refreshCount,
}: {
  experimentId: string;
  participantId: string;
  occurrences: readonly Occurrence[];
  /** Presses of the page's refresh control. Each one reads the history again as well. */
  refreshCount: number;
}) {
  const { load, refresh } = useParticipantHistory(experimentId, participantId);
  const seenRefresh = useRef(refreshCount);
  useEffect(() => {
    if (seenRefresh.current !== refreshCount) {
      seenRefresh.current = refreshCount;
      refresh();
    }
  }, [refreshCount, refresh]);
  let body;
  if (load.kind === 'loading') {
    body = (
      <Typography role="status" sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
        <CircularProgress size={20} aria-hidden />
        {historyLoadingText}
      </Typography>
    );
  } else if (load.kind === 'error') {
    body = (
      <div data-history-failed>
        <RetryNotice messageClass="MC-2" onRetry={refresh} />
      </div>
    );
  } else {
    body = (
      <Stack spacing={2}>
        {load.stale ? (
          <Alert
            severity="warning"
            data-history-stale
            action={
              <Button color="inherit" size="small" onClick={refresh}>
                {retryLabel}
              </Button>
            }
          >
            <MessageText
              messageClass="MC-6"
              time={formatReadTime(load.data.snapshot.read_marker)}
            />
          </Alert>
        ) : null}
        <MessageText messageClass="MC-21" variant="body2" />
        {load.data.integrity_warning ? (
          <Alert severity="warning">
            <MessageText messageClass="MC-22" />
          </Alert>
        ) : null}
        <HistoryBody history={load.data} occurrences={occurrences} onRetry={refresh} />
      </Stack>
    );
  }
  return (
    <Stack spacing={2} component="section" aria-label={historyHeading} data-history-section>
      <Typography variant="h3" component="h3" sx={{ fontSize: '1.375rem' }}>
        {historyHeading}
      </Typography>
      {body}
    </Stack>
  );
}
