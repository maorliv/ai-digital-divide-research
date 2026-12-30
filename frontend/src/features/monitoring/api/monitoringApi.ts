import { apiRequest, registerErrorMessages } from '../../../shared/api/index.ts';
import type { components } from '../../../shared/api/index.ts';

type Schemas = components['schemas'];

export type MonitoringOverview = Schemas['OverviewOut'];
export type RosterRow = Schemas['RosterRowDto'];
export type UnmatchedRecord = Schemas['UnmatchedRecordDto'];
export type ParticipationState = Schemas['ParticipationState'];
export type MessageClass = NonNullable<Schemas['StateDto']['message_class']>;

registerErrorMessages({
  experiment_not_found: 'לא ניתן לאמת שהניסוי קיים.',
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
