import { Navigate, type RouteObject } from 'react-router';

import { AreaHome, NotFound, RoleArea } from './RoleArea.tsx';

// Role areas. Features add their exported routes as children of the matching area. A route
// area is never a security boundary: access control belongs to the server, and synthetic V1
// has no researcher login (docs/known-gaps.md, KG-01).
export const appRoutes: RouteObject[] = [
  { index: true, element: <Navigate to="/participant" replace /> },
  {
    path: 'participant',
    element: <RoleArea />,
    children: [{ index: true, element: <AreaHome title="אזור המשתתף" /> }],
  },
  {
    path: 'researcher',
    element: <RoleArea />,
    children: [{ index: true, element: <AreaHome title="אזור החוקר" /> }],
  },
  { path: '*', element: <NotFound /> },
];
