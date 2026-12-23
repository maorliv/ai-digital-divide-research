import { Navigate, type RouteObject } from 'react-router';

import { ExperimentListPage } from './ExperimentListPage.tsx';
import { ExperimentShell } from './ExperimentShell.tsx';
import { EXPERIMENT_ROUTE_ID, experimentListLoader, experimentShellLoader } from './loaders.ts';
import { RouteError } from './RouteError.tsx';
import { experimentTabRoutes } from './tabRoutes.tsx';

/** Researcher routes of this feature, composed under the researcher area by `app/`. */
export const experimentsRoutes: RouteObject[] = [
  {
    path: 'experiments',
    errorElement: <RouteError />,
    children: [
      { index: true, element: <ExperimentListPage />, loader: experimentListLoader },
      {
        id: EXPERIMENT_ROUTE_ID,
        path: ':experimentId',
        element: <ExperimentShell />,
        loader: experimentShellLoader,
        children: [
          { index: true, element: <Navigate to="tasks" replace /> },
          ...experimentTabRoutes,
        ],
      },
    ],
  },
];
