import type { MonitoringOverview, ParticipationState, RosterRow } from '../api/monitoringApi.ts';
import { progressReadFailedReason } from '../messages.he.ts';

/** The last state read successfully for one participant, with the time it was read (DG-14). */
export interface EarlierState {
  state: ParticipationState;
  readMarker: string;
}

/**
 * Carries the earlier states over to a newly read response. A participant whose progress read
 * failed keeps the entry it had, unchanged and with its original time, and it is never replaced
 * by the unknown state. Any other readable state replaces the entry as a whole.
 */
export function nextEarlierStates(
  previous: ReadonlyMap<string, EarlierState>,
  overview: MonitoringOverview,
  rows: readonly RosterRow[],
): Map<string, EarlierState> {
  const next = new Map<string, EarlierState>();
  for (const row of rows) {
    const kept = previous.get(row.participant_id);
    if (row.state.reason !== progressReadFailedReason && row.state.value !== 'unknown') {
      next.set(row.participant_id, {
        state: row.state.value,
        readMarker: row.inputs.progress?.read_marker ?? overview.snapshot.read_marker,
      });
    } else if (kept) {
      next.set(row.participant_id, kept);
    }
  }
  return next;
}
