import type { ChatTurnResponse, InteractionMessage } from './api/chatApi.ts';

export type ChatStatus = 'loading' | 'ready' | 'history_failed' | 'unavailable';

/** The conversation of one activity. Messages are keyed by `interaction_id` (14.16). */
export interface ChatState {
  activityId: string;
  status: ChatStatus;
  messages: Readonly<Record<string, InteractionMessage>>;
}

export type ChatAction =
  | { type: 'history_requested'; activityId: string }
  | { type: 'history_loaded'; activityId: string; messages: InteractionMessage[] }
  | { type: 'history_failed'; activityId: string }
  | { type: 'turn_received'; activityId: string; turn: ChatTurnResponse }
  | { type: 'refused'; activityId: string };

export function initialChatState(activityId: string): ChatState {
  return { activityId, status: 'loading', messages: {} };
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
    case 'turn_received':
      return {
        ...state,
        messages: merge(state.messages, [
          action.turn.participant_message,
          action.turn.assistant_message,
        ]),
      };
    case 'refused':
      // A refusal drops the conversation from memory, not only from view (14.10, 14.15).
      return { ...state, status: 'unavailable', messages: {} };
  }
}

/** The messages in conversation order. */
export function orderedMessages(state: ChatState): InteractionMessage[] {
  return Object.values(state.messages).sort((a, b) => a.sequence - b.sequence);
}
