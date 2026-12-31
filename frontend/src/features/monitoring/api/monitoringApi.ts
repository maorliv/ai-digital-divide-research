import { apiRequest, registerErrorMessages } from '../../../shared/api/index.ts';
import type { components } from '../../../shared/api/index.ts';

type Schemas = components['schemas'];

export type MonitoringOverview = Schemas['OverviewOut'];
export type RosterRow = Schemas['RosterRowDto'];
export type UnmatchedRecord = Schemas['UnmatchedRecordDto'];
export type ParticipationState = Schemas['ParticipationState'];
export type MessageClass = NonNullable<Schemas['StateDto']['message_class']>;
export type ParticipantDetail = Schemas['ParticipantDetailOut'];
export type Occurrence = Schemas['OccurrenceDto'];
export type Timing = Schemas['TimingDto'];
export type TimedValue = Timing['values'][number];
export type RecordedSubmission = Schemas['RecordedSubmissionDto'];
export type SubmissionOut = Schemas['SubmissionOutDto'];
export type ExperiencedConfig = Schemas['ExperiencedConfigDto'];
export type PlannedConfig = Schemas['PlannedConfigDto'];
export type Label = Schemas['LabelDto'];
export type ParticipantHistory = Schemas['HistoryOut'];
export type OccurrenceHistory = Schemas['OccurrenceHistoryDto'];
export type HistoryMessage = Schemas['HistoryMessageDto'];

registerErrorMessages({
  experiment_not_found: 'לא ניתן לאמת שהניסוי קיים.',
  participant_not_in_experiment: 'המשתתף לא נמצא בניסוי זה',
});

/**
 * Reads the roster and summary of one experiment. The monitoring read is made by the view
 * itself, never by a route loader, so a navigation inside the experiment shell does not repeat it.
 * `requestGeneration` is echoed by the server and lets the view discard a late response.
 */
export function readMonitoringOverview(
  experimentId: string,
  signal?: AbortSignal,
  requestGeneration?: number,
): Promise<MonitoringOverview> {
  return apiRequest('GET', `/researcher/experiments/${experimentId}/monitoring/overview`, {
    query: { request_generation: requestGeneration },
    signal,
  });
}

/**
 * Reads one participant of one experiment. The identifier is the opaque route key and never a
 * participant code. Membership is decided by the server (13).
 */
export function readParticipantDetail(
  experimentId: string,
  participantId: string,
  signal?: AbortSignal,
  requestGeneration?: number,
): Promise<ParticipantDetail> {
  return apiRequest(
    'GET',
    `/researcher/experiments/${experimentId}/monitoring/participants/${participantId}`,
    { query: { request_generation: requestGeneration }, signal },
  );
}

/**
 * Reads the recorded conversation history of one participant. The server registers the route only
 * in Full V1, so the caller asks only after the detail returned the full scope.
 */
export function readParticipantHistory(
  experimentId: string,
  participantId: string,
  signal?: AbortSignal,
  requestGeneration?: number,
): Promise<ParticipantHistory> {
  return apiRequest(
    'GET',
    `/researcher/experiments/${experimentId}/monitoring/participants/${participantId}/history`,
    { query: { request_generation: requestGeneration }, signal },
  );
}
