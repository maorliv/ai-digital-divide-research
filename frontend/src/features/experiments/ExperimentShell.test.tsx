// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router';
import { afterEach, describe, expect, it } from 'vitest';
import type { ExperimentDetail } from './api.ts';
import { ExperimentShell } from './ExperimentShell.tsx';

afterEach(cleanup);

function detail(frozen: boolean): ExperimentDetail {
  return {
    id: 'e1',
    name: 'ניסוי הדגמה',
    frozen,
    updated_at: '2027-01-02T08:00:00Z',
    conditions: [],
    tasks: [],
    paths: [],
    summary: { path_count: 2, assignable_path_count: 1 },
  };
}

const tabRoutes: RouteObject[] = [
  { path: 'tasks', element: <p>משימות</p>, handle: { tab: { label: 'משימות' } } },
  {
    path: 'monitoring',
    element: <p>מעקב</p>,
    handle: { tab: { label: 'מעקב' } },
    children: [{ path: 'participants/:participantId', element: <p>פרט</p> }],
  },
];

function renderAt(path: string, frozen = false) {
  const router = createMemoryRouter(
    [
      {
        path: '/researcher/experiments/:experimentId',
        loader: () => detail(frozen),
        element: <ExperimentShell tabRoutes={tabRoutes} />,
        children: tabRoutes,
      },
    ],
    { initialEntries: [path] },
  );
  render(<RouterProvider router={router} />);
}

describe('ExperimentShell', () => {
  it('keeps the tab of a nested page selected', async () => {
    renderAt('/researcher/experiments/e1/monitoring/participants/pt-1');
    const tab = await screen.findByRole('tab', { name: 'מעקב' });
    expect(tab.getAttribute('aria-selected')).toBe('true');
    expect(screen.getByRole('tab', { name: 'משימות' }).getAttribute('aria-selected')).toBe('false');
  });

  it('states the read-only fact as a note with its unchanged text', async () => {
    renderAt('/researcher/experiments/e1/tasks', true);
    const note = await screen.findByRole('note');
    expect(note.textContent).toBe(
      'הניסוי ננעל לעריכה כי בוצע בו שיוך ראשון של משתתף, ולכן הוא במצב קריאה בלבד.',
    );
    expect(screen.queryByRole('alert')).toBeNull();
  });
});
