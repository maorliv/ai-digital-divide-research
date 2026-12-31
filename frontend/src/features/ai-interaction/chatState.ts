import type { ChatTurnResponse, InteractionMessage } from './api/chatApi.ts';
import type { ContentProblem } from './contentRules.ts';

export type ChatStatus = 'loading' | 'ready' | 'history_failed' | 'unavailable';

/**
 * The composer of one activity. `requestKey` identifies the message being sent; it and the draft
 * live in component memory only and are never written to browser storage (LD-10).
 */
export interface SendState {
  phase: 'idle' | 'pending' | 'validation_error' | 'send_failed';
  requestKey: string | null;
  problem: ContentProblem | null;
}

/** The conversation of one activity. Messages are keyed by `interaction_id` (14.16). */
export interface ChatState {
  activityId: string;
  status: ChatStatus;
  messages: Readonly<Record<string, InteractionMessage>>;
  draft: string;
  send: SendState;
}

export type ChatAction =
  | { type: 'history_requested'; activityId: string }
  | { type: 'history_loaded'; activityId: string; messages: InteractionMessage[] }
  | { type: 'history_failed'; activityId: string }
  | { type: 'draft_changed'; activityId: string; text: string }
  | { type: 'send_started'; activityId: string; requestKey: string }
  | { type: 'send_rejected'; activityId: string; problem: ContentProblem }
  | { type: 'send_failed'; activityId: string }
  | { type: 'turn_received'; activityId: string; turn: ChatTurnResponse }
  | { type: 'discarded'; activityId: string }
  | { type: 'refused'; activityId: string };

const idleSend: SendState = { phase: 'idle', requestKey: null, problem: null };

export function initialChatState(activityId: string): ChatState {
  return { activityId, status: 'loading', messages: {}, draft: '', send: idleSend };
}

function merge(
  messages: ChatState['messages'],
  incoming: InteractionMessage[],
): ChatState['messages'] {
  const merged = { ...messages };
  for (const message of incoming) {
    merged[message.interaction_id] = message;
  }
  return merged;
}

export function chatReducer(current: ChatState, action: ChatAction): ChatState {
  // A conversation belongs to one activity, so an action for another activity starts afresh.
  const state =
    action.activityId === current.activityId ? current : initialChatState(action.activityId);
  if (state.status === 'unavailable') {
    return state;
  }
  switch (action.type) {
    case 'history_requested':
      return { ...state, status: 'loading' };
    case 'history_loaded':
      return { ...state, status: 'ready', messages: merge(state.messages, action.messages) };
    case 'history_failed':
      return { ...state, status: 'history_failed' };
    case 'draft_changed':
      if (state.send.phase === 'pending') {
        return state;
      }
      // An edited text is a new message, so it no longer carries the old key (14.17).
      return { ...state, draft: action.text, send: idleSend };
    case 'send_started':
      return {
        ...state,
        send: { phase: 'pending', requestKey: action.requestKey, problem: null },
      };
    case 'send_rejected':
      // The text stays in the composer only and is not shown as sent (14.18).
      return {
        ...state,
        send: { phase: 'validation_error', requestKey: null, problem: action.problem },
      };
    case 'send_failed':
      // The key stays with the unchanged text, so sending it again cannot store a second turn.
      return { ...state, send: { ...state.send, phase: 'send_failed', problem: null } };
    case 'turn_received':
      return {
        ...state,
        messages: merge(state.messages, [
          action.turn.participant_message,
          action.turn.assistant_message,
        ]),
        draft: state.send.phase === 'pending' ? '' : state.draft,
        send: state.send.phase === 'pending' ? idleSend : state.send,
      };
    case 'discarded':
      // The key and the text are dropped, so the message can only come back as a new one (9.6).
      return state.send.phase === 'send_failed' ? { ...state, draft: '', send: idleSend } : state;
    case 'refused':
      // A refusal drops the conversation from memory, not only from view (14.10, 14.15).
      return { ...state, status: 'unavailable', messages: {}, draft: '', send: idleSend };
  }
}

/** The messages in conversation order. */
export function orderedMessages(state: ChatState): InteractionMessage[] {
  return Object.values(state.messages).sort((a, b) => a.sequence - b.sequence);
}
