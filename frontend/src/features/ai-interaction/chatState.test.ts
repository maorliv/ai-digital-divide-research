import { describe, expect, it } from 'vitest';
import type { InteractionMessage } from './api/chatApi.ts';
import { chatReducer, initialChatState, orderedMessages } from './chatState.ts';

const ACTIVITY = 'a1';

function message(sequence: number, sender: InteractionMessage['sender']): InteractionMessage {
  return {
    interaction_id: `id-${sequence}`,
    sequence,
    sender,
    content: `הודעה ${sequence}`,
    created_at: '2027-01-05T10:00:00Z',
  };
}

const m1 = message(1, 'participant');
const m2 = message(2, 'assistant');
const m3 = message(3, 'participant');
const m4 = message(4, 'assistant');

const sequences = (state: ReturnType<typeof initialChatState>) =>
  orderedMessages(state).map((item) => item.sequence);

describe('chatReducer (F-1)', () => {
  it('merges history and responses by interaction_id and shows each message once', () => {
    let state = chatReducer(initialChatState(ACTIVITY), {
      type: 'history_loaded',
      activityId: ACTIVITY,
      messages: [m1, m2],
    });
    state = chatReducer(state, {
      type: 'turn_received',
      activityId: ACTIVITY,
      turn: { participant_message: m3, assistant_message: m4 },
    });
    // A replay of the same turn and a later history read return the same records again.
    state = chatReducer(state, {
      type: 'turn_received',
      activityId: ACTIVITY,
      turn: { participant_message: m3, assistant_message: m4 },
    });
    state = chatReducer(state, {
      type: 'history_loaded',
      activityId: ACTIVITY,
      messages: [m1, m2, m3, m4],
    });
    expect(sequences(state)).toEqual([1, 2, 3, 4]);
  });

  it('sorts by sequence whatever order the messages arrive in', () => {
    let state = chatReducer(initialChatState(ACTIVITY), {
      type: 'turn_received',
      activityId: ACTIVITY,
      turn: { participant_message: m3, assistant_message: m4 },
    });
    state = chatReducer(state, {
      type: 'history_loaded',
      activityId: ACTIVITY,
      messages: [m2, m4, m1],
    });
    expect(sequences(state)).toEqual([1, 2, 3, 4]);
    expect(state.status).toBe('ready');
  });

  it('after a refusal ignores every late response and never re-enables the composer (F-2)', () => {
    let state = chatReducer(initialChatState(ACTIVITY), {
      type: 'history_loaded',
      activityId: ACTIVITY,
      messages: [m1, m2],
    });
    state = chatReducer(state, { type: 'draft_changed', activityId: ACTIVITY, text: 'טיוטה' });
    state = chatReducer(state, { type: 'send_started', activityId: ACTIVITY, requestKey: 'k1' });
    state = chatReducer(state, { type: 'refused', activityId: ACTIVITY });
    const refused = state;
    expect(refused).toMatchObject({ status: 'unavailable', messages: {}, draft: '' });

    state = chatReducer(state, {
      type: 'turn_received',
      activityId: ACTIVITY,
      turn: { participant_message: m3, assistant_message: m4 },
    });
    state = chatReducer(state, { type: 'history_loaded', activityId: ACTIVITY, messages: [m1] });
    state = chatReducer(state, { type: 'send_failed', activityId: ACTIVITY });
    state = chatReducer(state, { type: 'draft_changed', activityId: ACTIVITY, text: 'x' });
    expect(state).toBe(refused);
  });

  it('keeps the conversation of one activity only', () => {
    let state = chatReducer(initialChatState(ACTIVITY), {
      type: 'history_loaded',
      activityId: ACTIVITY,
      messages: [m1, m2],
    });
    state = chatReducer(state, { type: 'history_loaded', activityId: 'a2', messages: [m3] });
    expect(state.activityId).toBe('a2');
    expect(sequences(state)).toEqual([3]);
  });
});
