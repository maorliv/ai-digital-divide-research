import type { MonitoringOverview } from '../api/monitoringApi.ts';
import type { portionStatusLabels } from '../messages.he.ts';

export type Portion = keyof typeof portionStatusLabels;

/** What one source is: a failed refresh makes a current source stale, with its original time. */
export function portionOf(
  source: MonitoringOverview['sources'][number],
  stale: boolean,
): Portion | null {
  if (source.status === 'not_applicable') {
    return null;
  }
  if (source.status === 'unavailable') {
    return 'unavailable';
  }
  return stale ? 'stale' : 'current';
}
