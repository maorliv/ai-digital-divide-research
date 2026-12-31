import type { RouteObject } from 'react-router';
import { ParticipantDetailPage } from './detail/ParticipantDetailPage.tsx';
import { MonitoringLayout } from './MonitoringLayout.tsx';

/**
 * Tab route of this feature. `app/` composes it under the experiment shell. The `handle` has the
 * same shape the shell reads, but this feature does not import it from `experiments`. There is no
 * loader on purpose: the monitoring read is made by the view and is not repeated when the shell
 * loader runs again.
 */
export const monitoringTabRoutes: RouteObject[] = [
  {
    path: 'monitoring',
    element: <MonitoringLayout />,
    children: [{ path: 'participants/:participantId', element: <ParticipantDetailPage /> }],
    handle: { tab: { label: 'מעקב' } },
  },
];
