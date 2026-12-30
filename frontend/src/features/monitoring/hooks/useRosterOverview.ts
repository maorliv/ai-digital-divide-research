import { useCallback } from 'react';
import { getErrorMessage } from '../../../shared/api/index.ts';
import {
  readMonitoringOverview,
  type MonitoringOverview,
  type RosterRow,
} from '../api/monitoringApi.ts';
import { messageCatalog } from '../messages.he.ts';
import { nextEarlierStates, type EarlierState } from '../model/earlierStates.ts';
import type { Load } from '../model/retainedLoad.ts';
import { useRetainedLoad } from './useRetainedLoad.ts';

/** One applied response with the earlier states carried over from the responses before it. */
export interface RosterSnapshot {
  overview: MonitoringOverview;
  rows: RosterRow[];
  earlier: ReadonlyMap<string, EarlierState>;
}

/** A response that cannot be applied. It is a read problem and never an empty roster. */
export class RosterReadError extends Error {
  readonly reason: 'unreadable_roster' | 'wrong_experiment' | 'wrong_generation';
  constructor(reason: RosterReadError['reason']) {
    super(`Roster read rejected (${reason})`);
    this.name = 'RosterReadError';
    this.reason = reason;
  }
}

export function rosterErrorMessage(error: unknown): string {
  if (error instanceof RosterReadError && error.reason === 'unreadable_roster') {
    return messageCatalog['MC-13'];
  }
  return getErrorMessage(error instanceof RosterReadError ? null : error);
}

/**
 * Reads the overview of one experiment, in memory only, and again only when asked to. The result
 * is selected only when it was stored for the current experiment, so a changed experiment never
 * shows the previous one's data. A failed refresh keeps the earlier response as stale data.
 */
export function useRosterOverview(experimentId: string): {
  load: Load<RosterSnapshot>;
  refreshing: boolean;
  refresh: () => void;
} {
  const fetcher = useCallback(
    async (signal: AbortSignal, generation: number, previous: RosterSnapshot | null) => {
      const overview = await readMonitoringOverview(experimentId, signal, generation);
      // The identifier echoed by the server must be the one being viewed (11.10).
      if (overview.experiment_id !== experimentId) {
        throw new RosterReadError('wrong_experiment');
      }
      // So must the generation: a response of another refresh is never applied as this one.
      if (overview.snapshot.request_generation !== generation) {
        throw new RosterReadError('wrong_generation');
      }
      if (overview.rows === null || overview.rows === undefined) {
        throw new RosterReadError('unreadable_roster');
      }
      return {
        overview,
        rows: overview.rows,
        earlier: nextEarlierStates(previous?.earlier ?? new Map(), overview, overview.rows),
      };
    },
    [experimentId],
  );
  return useRetainedLoad<RosterSnapshot>(experimentId, fetcher);
}
