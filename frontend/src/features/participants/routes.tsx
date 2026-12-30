import type { LoaderFunctionArgs, RouteObject } from 'react-router';
import { readParticipantOverview } from './api/participantsApi.ts';
import { ParticipantsTab } from './ParticipantsTab.tsx';
import { keepRosterOnFilterChange } from './useRosterFilters.ts';

function participantOverviewLoader({ request, params }: LoaderFunctionArgs) {
  return readParticipantOverview(String(params.experimentId), request.signal);
}

/**
 * Tab route of this feature. `app/` composes it under the experiment shell. The `handle` has
 * the same shape the shell reads, but this feature does not import it from `experiments`.
 */
export const participantsTabRoutes: RouteObject[] = [
  {
    path: 'participants',
    element: <ParticipantsTab />,
    loader: participantOverviewLoader,
    shouldRevalidate: keepRosterOnFilterChange,
    handle: { tab: { label: 'משתתפים' } },
  },
];
