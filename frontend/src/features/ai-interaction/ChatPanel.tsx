import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Paper from '@mui/material/Paper';
import Typography from '@mui/material/Typography';
import { useEffect, useId, useReducer, useState } from 'react';
import { ApiError } from '../../shared/api/index.ts';
import { readChatHistory } from './api/chatApi.ts';
import type { InteractionMessage } from './api/chatApi.ts';
import { chatReducer, initialChatState, orderedMessages } from './chatState.ts';
import { chatMessages } from './messages.he.ts';

function isRefusal(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 401 || error.status === 403);
}

/**
 * The chat of one activity. Runtime mounts it only while chat is available and passes nothing
 * but the activity id. The panel keeps its own state and makes its requests through shared/api.
 */
export function ChatPanel({ activityId }: { activityId: string }) {
  const [state, dispatch] = useReducer(chatReducer, activityId, initialChatState);
  const [historyAttempt, setHistoryAttempt] = useState(0);
  const labelId = useId();

  useEffect(() => {
    const controller = new AbortController();
    readChatHistory(activityId, controller.signal).then(
      (history) => {
        if (!controller.signal.aborted) {
          dispatch({ type: 'history_loaded', activityId, messages: history.messages });
        }
      },
      (error: unknown) => {
        if (!controller.signal.aborted) {
          dispatch({ type: isRefusal(error) ? 'refused' : 'history_failed', activityId });
        }
      },
    );
    return () => controller.abort();
  }, [activityId, historyAttempt]);

  // Until the new activity's history arrives, nothing of the previous conversation shows.
  const view = state.activityId === activityId ? state : initialChatState(activityId);

  if (view.status === 'unavailable') {
    return <Alert severity="info">{chatMessages.unavailable}</Alert>;
  }

  const messages = orderedMessages(view);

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
      </Box>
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
