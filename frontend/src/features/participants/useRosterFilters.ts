import { useEffect, useRef } from 'react';
import {
  useLocation,
  useNavigation,
  useRevalidator,
  useSearchParams,
  type ShouldRevalidateFunctionArgs,
} from 'react-router';
import type { ParticipantStatus } from './api/participantsApi.ts';

const statuses: readonly ParticipantStatus[] = ['unassigned', 'assigned', 'locked'];

/** The `path` value that selects participants without a path. */
export const noPathFilter = 'none';

/**
 * A filter change only changes the query string. The roster is already loaded, so the loader must
 * not run again. Every other navigation and every explicit revalidation keeps the default.
 */
export function keepRosterOnFilterChange({
  currentUrl,
  nextUrl,
  defaultShouldRevalidate,
}: ShouldRevalidateFunctionArgs): boolean {
  if (currentUrl.pathname === nextUrl.pathname && currentUrl.search !== nextUrl.search) {
    return false;
  }
  return defaultShouldRevalidate;
}

export interface RosterFilters {
  status: ParticipantStatus | null;
  /** A path id of this experiment, `none`, or null for every path. */
  path: string | null;
  setStatus: (status: ParticipantStatus | null) => void;
  setPath: (path: string | null) => void;
  clear: () => void;
}

/**
 * Status and path filters held in the URL, so they survive a reload. Only these two keys are ever
 * written, and only an enumerated status and a path id. Unknown values are ignored, not shown as
 * an empty roster. The search text is deliberately not handled here.
 *
 * The experiment shell reads again on every navigation, so the URL changes only after that read.
 * The filters therefore come from the pending location while there is one: a choice shows at once,
 * and a second quick choice builds on the first instead of replacing it.
 */
export function useRosterFilters(pathIds: readonly string[]): RosterFilters {
  const [, setParams] = useSearchParams();
  const location = useLocation();
  const navigation = useNavigation();
  const { state: refreshState, revalidate } = useRevalidator();
  const pending = navigation.location?.pathname === location.pathname ? navigation.location : null;
  const params = new URLSearchParams((pending ?? location).search);

  // A filter change that meets a roster refresh, for example after a creation, cancels it and
  // does not read the roster itself. The refresh is run again once the filter is applied.
  const interruptedRefresh = useRef(false);
  useEffect(() => {
    if (navigation.state === 'loading' && refreshState === 'loading') {
      interruptedRefresh.current = true;
    } else if (
      interruptedRefresh.current &&
      navigation.state === 'idle' &&
      refreshState === 'idle'
    ) {
      interruptedRefresh.current = false;
      void revalidate();
    }
  }, [navigation.state, refreshState, revalidate]);

  const rawStatus = params.get('status');
  const rawPath = params.get('path');
  const status = statuses.find((candidate) => candidate === rawStatus) ?? null;
  const path =
    rawPath !== null && (rawPath === noPathFilter || pathIds.includes(rawPath)) ? rawPath : null;

  function update(key: 'status' | 'path', value: string | null) {
    const next = new URLSearchParams(params);
    if (value === null) next.delete(key);
    else next.set(key, value);
    setParams(next, { replace: true });
  }

  return {
    status,
    path,
    setStatus: (value) => update('status', value),
    setPath: (value) => update('path', value),
    clear() {
      const next = new URLSearchParams(params);
      next.delete('status');
      next.delete('path');
      setParams(next, { replace: true });
    },
  };
}
