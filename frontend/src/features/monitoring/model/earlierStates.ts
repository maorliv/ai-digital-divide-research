import type { MonitoringOverview, ParticipationState, RosterRow } from '../api/monitoringApi.ts';
import { progressReadFailedReason } from '../messages.he.ts';

/** The last state read successfully for one participant, with the time it was read (DG-14). */
export interface EarlierState {
  state: ParticipationState;
  readMarker: string;
}

const stateSources = ['plan', 'progress', 'submissions'] as const;
/** Missing-evidence codes that say the inputs themselves were unread, withheld or foreign. */
const taintedEvidence = new Set(['clean_read', 'progress_envelope_match', 'submissions_read']);

/**
 * Whether the state was derived from one consistent set of inputs. An unknown state can be: every
 * input was read and agrees, and the evidence is still not enough. An unknown state that comes
 * from a failed read, a contradiction or withheld records is not.
 */
function isConsistentState(row: RosterRow): boolean {
  if (row.state.value !== 'unknown') {
    return true;
  }
  return (
    row.state.reason !== progressReadFailedReason &&
    row.state.conflicts.length === 0 &&
    !row.state.missing_evidence.some((code) => taintedEvidence.has(code)) &&
    !stateSources.some((source) => row.inputs[source]?.status === 'unavailable')
  );
}

/**
 * Carries the earlier states over to a newly read response. A participant whose progress read
 * failed keeps the entry it had, unchanged and with its original time. Any state derived from
 * consistent inputs replaces the entry as a whole, including a consistent unknown (12.7).
 */
export function nextEarlierStates(
  previous: ReadonlyMap<string, EarlierState>,
  overview: MonitoringOverview,
  rows: readonly RosterRow[],
): Map<string, EarlierState> {
  const next = new Map<string, EarlierState>();
  for (const row of rows) {
    const kept = previous.get(row.participant_id);
    if (isConsistentState(row)) {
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
