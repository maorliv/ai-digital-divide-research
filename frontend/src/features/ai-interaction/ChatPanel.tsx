import SendIcon from '@mui/icons-material/Send';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Paper from '@mui/material/Paper';
import { alpha } from '@mui/material/styles';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { useEffect, useId, useReducer, useRef, useState } from 'react';
import type { KeyboardEvent } from 'react';
import { ApiError } from '../../shared/api/index.ts';
import { LoadingStatus } from '../../shared/components/index.ts';
import { participantFocusRing } from '../../shared/theme/index.ts';
import { readChatHistory, sendChatMessage } from './api/chatApi.ts';
import type { InteractionMessage } from './api/chatApi.ts';
import { chatReducer, initialChatState, orderedMessages } from './chatState.ts';
import type { ChatAction } from './chatState.ts';
import { checkContent } from './contentRules.ts';
import type { ContentProblem } from './contentRules.ts';
import { chatMessages, contentProblemMessages } from './messages.he.ts';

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

/** A send without a response by then is aborted and treated as an unknown outcome (LD-10). */
const SEND_TIMEOUT_MS = 30_000;

/**
 * The chat of one activity. Runtime mounts it only while chat is available and passes nothing
 * but the activity id. The panel keeps its own state and makes its requests through shared/api.
 */
export function ChatPanel({ activityId }: { activityId: string }) {
  const [state, dispatch] = useReducer(chatReducer, activityId, initialChatState);
  const [historyAttempt, setHistoryAttempt] = useState(0);
  const sendScope = useRef<AbortController | null>(null);
  // The key of the failed message whose Discard awaits confirmation. Every send closes it,
  // and a later failure has another key, so a stale confirmation never shows.
  const [discardKey, setDiscardKey] = useState<string | null>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const discardRef = useRef<HTMLButtonElement>(null);
  const confirmDiscardRef = useRef<HTMLButtonElement>(null);
  const wasConfirming = useRef(false);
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
  const confirmingDiscard =
    view.send.phase === 'send_failed' && discardKey !== null && discardKey === view.send.requestKey;

  // Keyboard focus follows the confirmation, so it is never left on a removed button: to the
  // confirm action when it opens, back to Discard on cancel, or to the composer after a discard.
  useEffect(() => {
    if (confirmingDiscard) {
      confirmDiscardRef.current?.focus();
    } else if (wasConfirming.current) {
      (discardRef.current ?? composerRef.current)?.focus();
    }
    wasConfirming.current = confirmingDiscard;
  }, [confirmingDiscard]);

  // The newest message stays in view inside the scrollable log. Only the log scrolls, never the
  // page, and keyboard focus is not moved.
  const messageCount = Object.keys(view.messages).length;
  const logRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const log = logRef.current;
    if (log) {
      log.scrollTop = log.scrollHeight;
    }
  }, [messageCount, view.status]);

  /**
   * Gives up on the failed message. The text does not return to the composer and nothing is
   * resent. History is read once; a turn that commits later shows once in a later read (F-5).
   */
  function discard() {
    dispatch({ type: 'discarded', activityId });
    setDiscardKey(null);
    setHistoryAttempt((attempt) => attempt + 1);
  }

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
    setDiscardKey(null);
    dispatch({ type: 'send_started', activityId, requestKey });
    // The request is aborted by its scope or by the timeout. Either way its response is never
    // applied; after a timeout the server may still store the turn, and a retry returns it.
    const request = new AbortController();
    const scopeSignal = scope.signal;
    const abandon = () => {
      clearTimeout(timer);
      request.abort();
    };
    const settle = () => {
      clearTimeout(timer);
      scopeSignal.removeEventListener('abort', abandon);
    };
    const timer = setTimeout(() => {
      settle();
      request.abort();
      dispatch({ type: 'send_failed', activityId });
    }, SEND_TIMEOUT_MS);
    scopeSignal.addEventListener('abort', abandon, { once: true });
    sendChatMessage(activityId, { request_key: requestKey, content }, request.signal).then(
      (turn) => {
        if (!request.signal.aborted) {
          settle();
          dispatch({ type: 'turn_received', activityId, turn });
        }
      },
      (error: unknown) => {
        if (request.signal.aborted) {
          return;
        }
        settle();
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
      sx={{ display: 'flex', flexDirection: 'column', gap: 2, p: { xs: 2, sm: 3 } }}
    >
      <Typography id={labelId} variant="h3" component="h2">
        {chatMessages.label}
      </Typography>
      {view.status === 'loading' && <LoadingStatus label={chatMessages.loading} />}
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
      {/* Only the conversation is live, so a new message is announced once and a wait, an error
          or a button never is. The history that is already there when the log appears is not
          read out again. The log is focusable so that the keyboard can scroll it. */}
      {(view.status === 'ready' || messages.length > 0) && (
        <Box
          ref={logRef}
          role="log"
          aria-live="polite"
          aria-labelledby={labelId}
          tabIndex={0}
          sx={{
            maxHeight: 480,
            overflowY: 'auto',
            borderRadius: 1,
            '&:focus-visible': { outline: participantFocusRing, outlineOffset: 2 },
          }}
        >
          {view.status === 'ready' && messages.length === 0 && (
            <Typography color="text.secondary">{chatMessages.empty}</Typography>
          )}
          {messages.length > 0 && (
            <Box
              component="ol"
              sx={{
                listStyle: 'none',
                m: 0,
                p: 0,
                display: 'flex',
                flexDirection: 'column',
                gap: 2,
              }}
            >
              {messages.map((message) => (
                <ChatMessage key={message.interaction_id} message={message} />
              ))}
            </Box>
          )}
        </Box>
      )}
      {view.status === 'ready' && (
        <Box role="status">
          {pending && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <CircularProgress size={20} aria-hidden />
              <Typography color="text.secondary">{chatMessages.pending}</Typography>
            </Box>
          )}
        </Box>
      )}
      {view.send.phase === 'send_failed' && (
        // Retry resends the same key and text. It exists only in memory, so a refresh or an
        // unmount removes it, and a refusal replaces the whole panel (14.11, 14.20). The
        // buttons sit below the text and wrap, so they stay usable at 200 percent text size.
        <Alert severity={confirmingDiscard ? 'warning' : 'error'}>
          {confirmingDiscard ? chatMessages.discardConfirm : chatMessages.sendFailed}
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mt: 1 }}>
            {confirmingDiscard ? (
              <>
                <Button
                  ref={confirmDiscardRef}
                  variant="outlined"
                  color="inherit"
                  onClick={discard}
                >
                  {chatMessages.discardConfirmAction}
                </Button>
                <Button variant="outlined" color="inherit" onClick={() => setDiscardKey(null)}>
                  {chatMessages.discardCancel}
                </Button>
              </>
            ) : (
              <>
                <Button variant="outlined" color="inherit" onClick={send}>
                  {chatMessages.retry}
                </Button>
                <Button
                  ref={discardRef}
                  variant="outlined"
                  color="inherit"
                  onClick={() => setDiscardKey(view.send.requestKey)}
                >
                  {chatMessages.discard}
                </Button>
              </>
            )}
          </Box>
        </Alert>
      )}
      {view.status === 'ready' && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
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
            inputRef={composerRef}
            helperText={problem ? contentProblemMessages[problem] : chatMessages.sendHint}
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
    // The participant's messages sit at the inline start and the replies at the inline end. The
    // sender name above each one says who wrote it, so the side and the tint are not the only cue.
    <Box
      component="li"
      sx={{
        alignSelf: fromParticipant ? 'flex-start' : 'flex-end',
        maxWidth: { xs: '100%', sm: '85%' },
        minWidth: 0,
      }}
    >
      <Typography
        variant="body2"
        color="text.secondary"
        component="p"
        sx={{ fontWeight: 500, mb: 0.5 }}
      >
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
          px: 2,
          py: 1.5,
          borderRadius: 2,
          border: 1,
          bgcolor: (theme) =>
            fromParticipant
              ? alpha(theme.palette.primary.main, 0.06)
              : theme.palette.background.paper,
          borderColor: (theme) =>
            fromParticipant ? alpha(theme.palette.primary.main, 0.18) : theme.palette.divider,
        }}
      >
        {message.content}
      </Box>
    </Box>
  );
}
