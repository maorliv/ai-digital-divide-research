import type { MonitoringOverview, ParticipationState } from '../api/monitoringApi.ts';

/** The order of the cards. A cancelled card is not part of this release. */
export const cardStates: readonly ParticipationState[] = [
  'unassigned',
  'not_started',
  'in_progress',
  'completed',
  'ended_without_completion',
  'unknown',
];

export interface CardView {
  state: ParticipationState;
  /** Null when the summary is unavailable. An unavailable summary is never shown as zero (5.6). */
  count: number | null;
}

/** One card per state. Every count comes from the server, and there is no total or percentage. */
export function toCardViews(summary: MonitoringOverview['summary']): CardView[] {
  const counts = summary.counts;
  return cardStates.map((state) => ({
    state,
    count: counts === null || counts === undefined ? null : (counts[state] ?? 0),
  }));
}

export function summaryAvailable(summary: MonitoringOverview['summary']): boolean {
  return summary.counts !== null && summary.counts !== undefined;
}
