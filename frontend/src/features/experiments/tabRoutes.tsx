import type { RouteObject } from 'react-router';

import { PathsTab } from './PathsTab.tsx';
import { TasksTab } from './TasksTab.tsx';

/** Metadata a child route sets in `handle` to appear as a tab of the experiment shell. */
export interface TabHandle {
  tab: { label: string };
}

export function isTabHandle(handle: unknown): handle is TabHandle {
  return typeof handle === 'object' && handle !== null && 'tab' in handle;
}

/** Child routes of the experiment shell. Tabs are built from their `handle`. */
export const experimentTabRoutes: RouteObject[] = [
  {
    path: 'tasks',
    element: <TasksTab />,
    handle: { tab: { label: 'משימות' } } satisfies TabHandle,
  },
  {
    path: 'paths',
    element: <PathsTab />,
    handle: { tab: { label: 'מסלולים' } } satisfies TabHandle,
  },
];
