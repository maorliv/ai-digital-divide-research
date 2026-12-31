import { apiRequest } from '../../../shared/api/index.ts';
import type { components } from '../../../shared/api/index.ts';

type Schemas = components['schemas'];

export type InteractionMessage = Schemas['InteractionMessage'];
export type ChatHistoryResponse = Schemas['ChatHistoryResponse'];
export type ChatTurnResponse = Schemas['ChatTurnResponse'];
export type SendMessageRequest = Schemas['SendMessageRequest'];

/** Reads the persisted conversation of one activity. The shared layer attaches the credential. */
export function readChatHistory(
  activityId: string,
  signal?: AbortSignal,
): Promise<ChatHistoryResponse> {
  return apiRequest('GET', `/ai-interaction/activities/${activityId}/messages`, { signal });
}

/** Sends one message of one activity and resolves with the stored turn. */
export function sendChatMessage(
  activityId: string,
  body: SendMessageRequest,
  signal?: AbortSignal,
): Promise<ChatTurnResponse> {
  return apiRequest('POST', `/ai-interaction/activities/${activityId}/messages`, {
    body,
    signal,
  });
}
