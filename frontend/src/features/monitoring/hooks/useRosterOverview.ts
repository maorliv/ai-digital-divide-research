import { useEffect, useState } from 'react';
import { getErrorMessage } from '../../../shared/api/index.ts';
import {
  readMonitoringOverview,
  type MonitoringOverview,
  type RosterRow,
} from '../api/monitoringApi.ts';
import { messageCatalog } from '../messages.he.ts';

export type RosterLoad =
  | { kind: 'loading' }
  | { kind: 'error'; message: string; retry: () => void }
  | { kind: 'ready'; data: MonitoringOverview; rows: RosterRow[] };

type Outcome =
  | { key: string; kind: 'error'; message: string }
  | { key: string; kind: 'ready'; data: MonitoringOverview };

/**
 * Reads the overview of one experiment, in memory only. The result is selected only when it was
 * stored for the current experiment, so a changed experiment never shows the previous one's data.
 * A failed read is an error and never an empty roster.
 */
export function useRosterOverview(experimentId: string): RosterLoad {
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    readMonitoringOverview(experimentId, controller.signal)
      .then((data) => {
        // The identifier echoed by the server must be the one being viewed (11.10).
        if (controller.signal.aborted) {
          return;
        }
        if (data.experiment_id !== experimentId) {
          setOutcome({ key: experimentId, kind: 'error', message: getErrorMessage(null) });
        } else if (data.rows === null) {
          // The roster could not be established. That is a read problem, never an empty roster.
          setOutcome({ key: experimentId, kind: 'error', message: messageCatalog['MC-13'] });
        } else {
          setOutcome({ key: experimentId, kind: 'ready', data });
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setOutcome({ key: experimentId, kind: 'error', message: getErrorMessage(error) });
        }
      });
    return () => controller.abort();
  }, [experimentId, attempt]);

  if (outcome === null || outcome.key !== experimentId) {
    return { kind: 'loading' };
  }
  if (outcome.kind === 'error') {
    return {
      kind: 'error',
      message: outcome.message,
      retry: () => {
        setOutcome(null);
        setAttempt((value) => value + 1);
      },
    };
  }
  return { kind: 'ready', data: outcome.data, rows: outcome.data.rows ?? [] };
}
