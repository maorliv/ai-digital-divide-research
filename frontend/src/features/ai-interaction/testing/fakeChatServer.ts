import type { ChatTurnResponse, InteractionMessage, SendMessageRequest } from '../api/chatApi.ts';

/**
 * A fake of the two chat endpoints for component tests. It follows the contract: every request
 * is authorized against the activity state at the moment the server processes it, a turn is
 * stored whole, and the same key with the same text replays the stored turn. The test decides
 * when a send is processed (`commit`) and when its response reaches the client (`respond`).
 * Abort signals are recorded but ignored, so the panel's own discard rule is what is tested.
 */
export interface PendingSend {
  activityId: string;
  body: SendMessageRequest;
  signal: AbortSignal | null | undefined;
  /** Authorizes and stores the turn now, unless the reply was overridden. */
  commit(): void;
  /** Delivers the response, committing first if that has not happened. */
  respond(): Promise<void>;
  /** Delivers this status and body instead of the normal outcome. Nothing is stored. */
  reply(status: number, body: unknown): Promise<void>;
}

const URL_PATTERN = /^\/api\/v1\/ai-interaction\/activities\/([^/]+)\/messages$/;

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const refusal = { status: 403, body: { detail: { code: 'chat_unavailable' } } };

export class FakeChatServer {
  readonly sends: PendingSend[] = [];
  private readonly active: Set<string>;
  private readonly conversations = new Map<string, InteractionMessage[]>();
  private readonly turnsByKey = new Map<string, ChatTurnResponse>();

  constructor(activeActivityIds: string[]) {
    this.active = new Set(activeActivityIds);
  }

  /** The activity leaves `in_progress`, for example because its submission committed. */
  end(activityId: string): void {
    this.active.delete(activityId);
  }

  stored(activityId: string): InteractionMessage[] {
    return [...(this.conversations.get(activityId) ?? [])];
  }

  readonly fetch = (url: string, init?: RequestInit): Promise<Response> => {
    const match = URL_PATTERN.exec(url);
    if (!match) {
      throw new Error(`Unexpected request ${url}`);
    }
    const activityId = match[1];
    if (init?.method === 'GET') {
      return Promise.resolve(
        this.active.has(activityId)
          ? jsonResponse(200, { messages: this.stored(activityId) })
          : jsonResponse(refusal.status, refusal.body),
      );
    }
    return new Promise((resolve) => {
      let outcome: { status: number; body: unknown } | null = null;
      const body = JSON.parse(init?.body as string) as SendMessageRequest;
      const commit = () => {
        outcome ??= this.process(activityId, body);
      };
      const deliver = async (status: number, payload: unknown) => {
        resolve(jsonResponse(status, payload));
        // Let the client's promise chain run before the test asserts.
        await new Promise((settle) => setTimeout(settle, 0));
      };
      this.sends.push({
        activityId,
        body,
        signal: init?.signal,
        commit,
        respond: () => {
          commit();
          const { status, body: payload } = outcome as { status: number; body: unknown };
          return deliver(status, payload);
        },
        reply: (status, payload) => deliver(status, payload),
      });
    });
  };

  private process(activityId: string, body: SendMessageRequest) {
    if (!this.active.has(activityId)) {
      return refusal;
    }
    const conversation = this.conversations.get(activityId) ?? [];
    const replayed = this.turnsByKey.get(body.request_key);
    if (replayed) {
      return replayed.participant_message.content === body.content
        ? { status: 200, body: replayed }
        : { status: 409, body: { detail: { code: 'request_key_reuse' } } };
    }
    const sequence = conversation.length + 1;
    const participant: InteractionMessage = {
      interaction_id: `${activityId}-${sequence}`,
      sequence,
      sender: 'participant',
      content: body.content,
      created_at: '2027-01-05T10:00:00Z',
    };
    const assistant: InteractionMessage = {
      interaction_id: `${activityId}-${sequence + 1}`,
      sequence: sequence + 1,
      sender: 'assistant',
      content: `תשובה מדומה ${sequence + 1}`,
      created_at: '2027-01-05T10:00:01Z',
    };
    const turn = { participant_message: participant, assistant_message: assistant };
    this.turnsByKey.set(body.request_key, turn);
    this.conversations.set(activityId, [...conversation, participant, assistant]);
    return { status: 200, body: turn };
  }
}
