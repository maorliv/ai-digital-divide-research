import type { ParticipantState, ParticipantStatus } from './api/participantsApi.ts';

export interface RosterCounts {
  all: number;
  unassigned: number;
  assigned: number;
  locked: number;
}

/** Counts are always computed over the whole experiment, never over a filtered view. */
export function countParticipants(participants: readonly ParticipantState[]): RosterCounts {
  const counts: RosterCounts = { all: participants.length, unassigned: 0, assigned: 0, locked: 0 };
  for (const participant of participants) {
    counts[participant.status] += 1;
  }
  return counts;
}

export interface RosterFilter {
  status?: ParticipantStatus | null;
  /** A path id, or `none` for participants without a path. */
  path?: string | null;
  /** Text typed in the search field. It is matched in the browser only and never leaves it. */
  search?: string | null;
}

/** Filters keep the server order. The roster is never re-sorted, least of all by fill level. */
export function filterRoster(
  participants: readonly ParticipantState[],
  filter: RosterFilter,
): ParticipantState[] {
  const needle = filter.search?.trim() ?? '';
  return participants.filter((participant) => {
    if (needle && !participant.code.includes(needle)) return false;
    if (filter.status && participant.status !== filter.status) return false;
    if (filter.path === 'none') return participant.assigned_path_id === null;
    if (filter.path) return participant.assigned_path_id === filter.path;
    return true;
  });
}
