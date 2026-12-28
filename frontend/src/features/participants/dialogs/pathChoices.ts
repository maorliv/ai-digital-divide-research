import { describeIssue } from '../../../shared/messages/reasonMessages.he.ts';
import type { AssignmentPreview, ParticipantState } from '../api/participantsApi.ts';

export interface PathChoice {
  pathId: string;
  name: string;
  assignable: boolean;
  /** One Hebrew sentence per issue of the preview. Empty for an assignable path. */
  reasons: string[];
  /** Roster counts, informational only. They never take part in eligibility. */
  participantCount: number;
  lockedCount: number;
  isCurrent: boolean;
}

/**
 * Builds the choices from the preview alone, in the preview's order. Eligibility and reasons come
 * from the preview. The roster only supplies counts, and a path missing from it counts as zero.
 */
export function buildPathChoices(
  preview: AssignmentPreview,
  participants: readonly ParticipantState[],
  currentPathId: string | null,
): PathChoice[] {
  const counts = new Map<string, { total: number; locked: number }>();
  for (const participant of participants) {
    if (participant.assigned_path_id === null) continue;
    const entry = counts.get(participant.assigned_path_id) ?? { total: 0, locked: 0 };
    entry.total += 1;
    if (participant.status === 'locked') entry.locked += 1;
    counts.set(participant.assigned_path_id, entry);
  }
  return preview.paths.map((path) => ({
    pathId: path.path_id,
    name: path.path_name,
    assignable: path.assignable,
    reasons: path.issues.map(describeIssue),
    participantCount: counts.get(path.path_id)?.total ?? 0,
    lockedCount: counts.get(path.path_id)?.locked ?? 0,
    isCurrent: path.path_id === currentPathId,
  }));
}
