import { Navigate, type RouteObject } from 'react-router';

import { ExperimentListPage } from './ExperimentListPage.tsx';
import { ExperimentShell } from './ExperimentShell.tsx';
import { EXPERIMENT_ROUTE_ID, experimentListLoader, experimentShellLoader } from './loaders.ts';
import { RouteError } from './RouteError.tsx';
import { experimentTabRoutes } from './tabRoutes.tsx';

/**
 * Researcher routes of this feature, composed under the researcher area by `app/`. Tab routes of
 * other features are passed in by `app/` so this feature imports none of them.
 */
export function createExperimentsRoutes(extraTabRoutes: RouteObject[] = []): RouteObject[] {
  const tabRoutes = [...experimentTabRoutes, ...extraTabRoutes];
  return [
  {
    path: 'experiments',
    errorElement: <RouteError />,
    children: [
      { index: true, element: <ExperimentListPage />, loader: experimentListLoader },
      {
        id: EXPERIMENT_ROUTE_ID,
        path: ':experimentId',
        element: <ExperimentShell tabRoutes={tabRoutes} />,
        loader: experimentShellLoader,
        children: [
          { index: true, element: <Navigate to="tasks" replace /> },
          ...tabRoutes,
        ],
      },
    ],
  },
  ];
}

export const experimentsRoutes = createExperimentsRoutes();
