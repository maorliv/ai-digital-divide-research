import { apiRequest } from '../../../shared/api/index.ts';
import type { components } from '../../../shared/api/index.ts';

type Schemas = components['schemas'];

export type ParticipantOverview = Schemas['ParticipantOverviewOut'];
export type ParticipantState = Schemas['ParticipantStateOut'];
export type ParticipantStatus = ParticipantState['status'];

export function readParticipantOverview(
  experimentId: string,
  signal?: AbortSignal,
): Promise<ParticipantOverview> {
  return apiRequest('GET', `/researcher/experiments/${experimentId}/participant-overview`, {
    signal,
  });
}
export type AssignmentPreview = Schemas['AssignmentPreviewOut'];

/** The only source of the freeze warning, the path names, their eligibility and the confirmation. */
export function readAssignmentPreview(
  experimentId: string,
  signal?: AbortSignal,
): Promise<AssignmentPreview> {
  return apiRequest('GET', `/researcher/experiments/${experimentId}/assignment-preview`, {
    signal,
  });
}

export type CreationRequest = Schemas['CreationRequest'];
export type CreationResult = Schemas['CreationOut'];

/** Longer than any normal creation. After it the outcome is unknown and can be reconciled. */
export const CREATION_TIMEOUT_MS = 30_000;

/** The body carries the same `request_id` and `path_id` on every send of one logical submission. */
export function createParticipant(
  experimentId: string,
  body: CreationRequest,
): Promise<CreationResult> {
  return apiRequest('POST', `/researcher/experiments/${experimentId}/participants`, {
    body,
    signal: AbortSignal.timeout(CREATION_TIMEOUT_MS),
  });
}

export type AssignmentRequest = Schemas['AssignmentRequest'];
export type AssignmentWrite = Schemas['AssignmentWriteOut'];

export function assignPath(
  participantId: string,
  body: AssignmentRequest,
): Promise<AssignmentWrite> {
  return apiRequest('PUT', `/researcher/participants/${participantId}/assignment`, { body });
}

/** `expectedPathId` is always sent, as the path shown as current or an explicit null. */
export function unassignPath(
  participantId: string,
  expectedPathId: string | null,
): Promise<AssignmentWrite> {
  return apiRequest('DELETE', `/researcher/participants/${participantId}/assignment`, {
    body: { expected_path_id: expectedPathId },
  });
}
