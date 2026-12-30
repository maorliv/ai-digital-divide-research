import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import { Link, Navigate, type RouteObject } from 'react-router';

import { createExperimentsRoutes } from '../features/experiments/index.ts';
import { monitoringTabRoutes } from '../features/monitoring/index.ts';
import { participantsTabRoutes } from '../features/participants/index.ts';
import { runtimeRoutes } from '../features/runtime/index.ts';
import { AreaHome, NotFound, RoleArea } from './RoleArea.tsx';

// Role areas. Features add their exported routes as children of the matching area. A route
// area is never a security boundary: access control belongs to the server, and synthetic V1
// has no researcher login (docs/known-gaps.md, KG-01).
export const appRoutes: RouteObject[] = [
  { index: true, element: <Navigate to="/participant" replace /> },
  {
    path: 'participant',
    element: <RoleArea />,
    children: runtimeRoutes,
  },
  {
    path: 'researcher',
    element: <RoleArea />,
    children: [
      {
        index: true,
        element: (
          <Stack spacing={3} sx={{ alignItems: 'flex-start' }}>
            <AreaHome title="אזור החוקר" />
            <Button component={Link} to="experiments" variant="contained">
              ניסויים
            </Button>
          </Stack>
        ),
      },
      ...createExperimentsRoutes([...participantsTabRoutes, ...monitoringTabRoutes]),
    ],
  },
  { path: '*', element: <NotFound /> },
];
