import { ApiError, apiRequest } from '../../../shared/api/index.ts';
import type { components } from '../../../shared/api/index.ts';

type Schemas = components['schemas'];
export type SessionState = Schemas['SessionState'];
export type ActivityPayload = Schemas['ActivityPayload'];
export type EntryResponse = Schemas['EntryResponse'];
export type SubmissionConfirmation = Schemas['SubmissionConfirmation'];

/** The code travels only in the request body. */
export function enter(participantCode: string): Promise<EntryResponse> {
  const body: Schemas['EntryRequest'] = { participant_code: participantCode };
  return apiRequest('POST', '/runtime/entry', { body });
}

export function readSession(): Promise<SessionState> {
  return apiRequest('GET', '/runtime/session');
}

/** A null reference is sent only for the first start, before any activity id exists. */
export function startCurrent(expectedActivityId: string | null): Promise<ActivityPayload> {
  const body: Schemas['StartRequest'] =
    expectedActivityId === null ? {} : { expected_activity_id: expectedActivityId };
  return apiRequest('POST', '/runtime/activities/current/start', { body });
}

/** The key travels only in the `Idempotency-Key` header; the answer only in the body. */
export function submitAnswer(
  activityId: string,
  idempotencyKey: string,
  rawOutput: string,
): Promise<SubmissionConfirmation> {
  const body: Schemas['SubmissionRequest'] = { raw_output: rawOutput };
  return apiRequest('POST', `/runtime/activities/${encodeURIComponent(activityId)}/submission`, {
    body,
    headers: { 'Idempotency-Key': idempotencyKey },
  });
}

/** The session state carried by a 409 `activity_changed`, else null. */
export function changedSession(error: unknown): SessionState | null {
  if (!(error instanceof ApiError) || error.code !== 'activity_changed') {
    return null;
  }
  const session = (error.detail as { session?: unknown }).session;
  return session && typeof session === 'object' ? (session as SessionState) : null;
}

export function isInvalidCredential(error: unknown): boolean {
  return error instanceof ApiError && error.code === 'invalid_credential';
}
