import SendIcon from '@mui/icons-material/Send';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Paper from '@mui/material/Paper';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { useEffect, useId, useReducer, useRef, useState } from 'react';
import type { KeyboardEvent } from 'react';
import { ApiError } from '../../shared/api/index.ts';
import { readChatHistory, sendChatMessage } from './api/chatApi.ts';
import type { InteractionMessage } from './api/chatApi.ts';
import { chatReducer, initialChatState, orderedMessages } from './chatState.ts';
import type { ChatAction } from './chatState.ts';
import { checkContent } from './contentRules.ts';
import type { ContentProblem } from './contentRules.ts';
import { chatMessages } from './messages.he.ts';

function isRefusal(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 401 || error.status === 403);
}

/** Maps a 422 to the content rule it names. Messages are chosen by `type`, never by text. */
function contentProblemOf(error: unknown): ContentProblem | null {
  if (!(error instanceof ApiError) || error.status !== 422) {
    return null;
  }
  const types = error.validationIssues.map((issue) => issue.type);
  if (types.includes('blank_content')) {
    return 'blank_content';
  }
  if (types.includes('string_too_long')) {
    return 'too_long';
  }
  return null;
}

function sendErrorAction(activityId: string, error: unknown): ChatAction {
  if (isRefusal(error)) {
    return { type: 'refused', activityId };
  }
  const problem = contentProblemOf(error);
  return problem
    ? { type: 'send_rejected', activityId, problem }
    : { type: 'send_failed', activityId };
}

const problemMessages: Record<ContentProblem, string> = {
  blank_content: chatMessages.blankContent,
  too_long: chatMessages.tooLong,
};

/**
 * The chat of one activity. Runtime mounts it only while chat is available and passes nothing
 * but the activity id. The panel keeps its own state and makes its requests through shared/api.
 */
export function ChatPanel({ activityId }: { activityId: string }) {
  const [state, dispatch] = useReducer(chatReducer, activityId, initialChatState);
  const [historyAttempt, setHistoryAttempt] = useState(0);
  const sendScope = useRef<AbortController | null>(null);
  const labelId = useId();

  // A send belongs to the activity it was made for. Changing the activity, unmounting or a
  // refusal aborts it, and the response of an aborted send is never applied (14.14, 14.15).
  useEffect(() => {
    const scope = new AbortController();
    sendScope.current = scope;
    return () => scope.abort();
  }, [activityId]);

  useEffect(() => {
    const controller = new AbortController();
    readChatHistory(activityId, controller.signal).then(
      (history) => {
        if (!controller.signal.aborted) {
          dispatch({ type: 'history_loaded', activityId, messages: history.messages });
        }
      },
      (error: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        if (isRefusal(error)) {
          sendScope.current?.abort();
        }
        dispatch({ type: isRefusal(error) ? 'refused' : 'history_failed', activityId });
      },
    );
    return () => controller.abort();
  }, [activityId, historyAttempt]);

  // Until the new activity's history arrives, nothing of the previous conversation shows.
  const view = state.activityId === activityId ? state : initialChatState(activityId);
  const pending = view.send.phase === 'pending';

  function send() {
    const scope = sendScope.current;
    if (view.status !== 'ready' || pending || !scope) {
      return;
    }
    const content = view.draft;
    const problem = checkContent(content);
    if (problem) {
      dispatch({ type: 'send_rejected', activityId, problem });
      return;
    }
    // A failed send keeps its key while the text is unchanged; any other send is a new message.
    const requestKey =
      view.send.phase === 'send_failed' && view.send.requestKey
        ? view.send.requestKey
        : crypto.randomUUID();
    dispatch({ type: 'send_started', activityId, requestKey });
    sendChatMessage(activityId, { request_key: requestKey, content }, scope.signal).then(
      (turn) => {
        if (!scope.signal.aborted) {
          dispatch({ type: 'turn_received', activityId, turn });
        }
      },
      (error: unknown) => {
        if (scope.signal.aborted) {
          return;
        }
        // After a refusal nothing of this activity is applied any more (14.15).
        if (isRefusal(error)) {
          scope.abort();
        }
        dispatch(sendErrorAction(activityId, error));
      },
    );
  }

  function handleComposerKeyDown(event: KeyboardEvent) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      send();
    }
  }

  if (view.status === 'unavailable') {
    return <Alert severity="info">{chatMessages.unavailable}</Alert>;
  }

  const messages = orderedMessages(view);
  const problem = view.send.phase === 'validation_error' ? view.send.problem : null;

  return (
    <Paper
      component="section"
      variant="outlined"
      aria-labelledby={labelId}
      sx={{ display: 'flex', flexDirection: 'column', gap: 2, p: 2 }}
    >
      <Typography id={labelId} variant="h3" component="h2">
        {chatMessages.label}
      </Typography>
      <Box role="log" aria-live="polite" sx={{ maxHeight: 480, overflowY: 'auto' }}>
        {view.status === 'loading' && <CircularProgress aria-label={chatMessages.loading} />}
        {view.status === 'history_failed' && (
          <Alert
            severity="error"
            action={
              <Button
                variant="outlined"
                color="inherit"
                onClick={() => {
                  dispatch({ type: 'history_requested', activityId });
                  setHistoryAttempt((attempt) => attempt + 1);
                }}
              >
                {chatMessages.retry}
              </Button>
            }
          >
            {chatMessages.historyFailed}
          </Alert>
        )}
        {view.status === 'ready' && messages.length === 0 && (
          <Typography color="text.secondary">{chatMessages.empty}</Typography>
        )}
        {messages.length > 0 && (
          <Box
            component="ol"
            sx={{ listStyle: 'none', m: 0, p: 0, display: 'flex', flexDirection: 'column', gap: 2 }}
          >
            {messages.map((message) => (
              <ChatMessage key={message.interaction_id} message={message} />
            ))}
          </Box>
        )}
        {pending && (
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 2 }}>
            <CircularProgress size={20} aria-hidden />
            <Typography color="text.secondary">{chatMessages.pending}</Typography>
          </Box>
        )}
        {view.send.phase === 'send_failed' && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {chatMessages.sendFailed}
          </Alert>
        )}
      </Box>
      {view.status === 'ready' && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
          {/* The text stays here, read-only, while pending; it is not shown as sent (14.6). */}
          <TextField
            label={chatMessages.composerLabel}
            multiline
            minRows={3}
            maxRows={10}
            value={view.draft}
            onChange={(event) =>
              dispatch({ type: 'draft_changed', activityId, text: event.target.value })
            }
            onKeyDown={handleComposerKeyDown}
            error={problem !== null}
            helperText={problem ? problemMessages[problem] : chatMessages.sendHint}
            slotProps={{ input: { readOnly: pending }, htmlInput: { dir: 'auto' } }}
          />
          <Box>
            <Button
              variant="contained"
              onClick={send}
              disabled={pending}
              endIcon={
                <SendIcon
                  sx={{ transform: (theme) => (theme.direction === 'rtl' ? 'scaleX(-1)' : 'none') }}
                />
              }
            >
              {chatMessages.send}
            </Button>
          </Box>
        </Box>
      )}
    </Paper>
  );
}

function ChatMessage({ message }: { message: InteractionMessage }) {
  const fromParticipant = message.sender === 'participant';
  return (
    <Box component="li">
      <Typography variant="body2" color="text.secondary" component="p" sx={{ fontWeight: 500 }}>
        {fromParticipant ? chatMessages.senderParticipant : chatMessages.senderAssistant}
      </Typography>
      {/* One text node: markup is never interpreted, whitespace and line breaks are kept. */}
      <Box
        dir="auto"
        data-message-text
        sx={{
          whiteSpace: 'pre-wrap',
          overflowWrap: 'anywhere',
          unicodeBidi: 'plaintext',
          p: 1,
          borderRadius: 1,
          bgcolor: fromParticipant ? 'background.default' : 'background.paper',
          border: 1,
          borderColor: 'divider',
        }}
      >
        {message.content}
      </Box>
    </Box>
  );
}
