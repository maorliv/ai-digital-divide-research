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
export type AssignmentRequest = Schemas['AssignmentRequest'];
export type AssignmentWrite = Schemas['AssignmentWriteOut'];

export function assignPath(
  participantId: string,
  body: AssignmentRequest,
): Promise<AssignmentWrite> {
  return apiRequest('PUT', `/researcher/participants/${participantId}/assignment`, { body });
}

export function unassignPath(participantId: string): Promise<AssignmentWrite> {
  return apiRequest('DELETE', `/researcher/participants/${participantId}/assignment`);
}
