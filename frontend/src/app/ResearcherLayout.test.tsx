// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it } from 'vitest';
import { ResearcherLayout, ResearcherLoading } from './ResearcherLayout.tsx';

afterEach(cleanup);

function renderAt(path: string, loader?: () => Promise<unknown>) {
  const router = createMemoryRouter(
    [
      {
        path: '/researcher',
        element: <ResearcherLayout />,
        hydrateFallbackElement: <ResearcherLoading />,
        children: [
          { index: true, element: <p>בית</p> },
          {
            path: 'experiments',
            children: [
              { index: true, element: <p>רשימה</p> },
              {
                path: ':experimentId',
                loader: loader ?? (() => ({ name: 'ניסוי הדגמה' })),
                element: <Outlet />,
                children: [
                  { path: 'tasks', element: <p>משימות</p>, handle: { tab: { label: 'משימות' } } },
                ],
              },
            ],
          },
        ],
      },
      { path: '/participant', element: <p>משתתף</p> },
    ],
    { initialEntries: [path] },
  );
  render(<RouterProvider router={router} />);
  return router;
}

describe('ResearcherLayout', () => {
  it('offers the way back to the experiment list from every researcher page', async () => {
    renderAt('/researcher/experiments/e1/tasks');
    await screen.findByText('משימות', { selector: 'p' });
    const nav = screen.getByRole('navigation', { name: 'אזור החוקר' });
    expect(nav.querySelector('a')?.getAttribute('href')).toBe('/researcher/experiments');
    expect(screen.getByRole('link', { name: 'אזור החוקר' }).getAttribute('href')).toBe(
      '/researcher',
    );
    expect(screen.getByRole('main')).toBeTruthy();
  });

  it('marks the experiment list link as the current page only on the list', async () => {
    renderAt('/researcher/experiments');
    await screen.findByText('רשימה');
    expect(screen.getByRole('link', { name: 'ניסויים' }).getAttribute('aria-current')).toBe('page');
  });

  it('builds the tab title from texts already on screen', async () => {
    renderAt('/researcher/experiments/e1/tasks');
    await screen.findByText('משימות', { selector: 'p' });
    await waitFor(() => {
      expect(document.title).toBe('משימות | ניסוי הדגמה | אזור החוקר');
    });
  });

  it('restores the previous title when the researcher area is left', async () => {
    document.title = 'כותרת קודמת';
    const router = renderAt('/researcher');
    await waitFor(() => {
      expect(document.title).toBe('אזור החוקר');
    });
    await router.navigate('/participant');
    await screen.findByText('משתתף');
    expect(document.title).toBe('כותרת קודמת');
  });

  it('announces one loading status while the first loader runs', async () => {
    renderAt('/researcher/experiments/e1/tasks', () => new Promise(() => {}));
    const status = await screen.findByRole('status');
    expect(status.textContent).toBe('טוען…');
    expect(screen.queryByRole('progressbar')).toBeNull();
    expect(screen.getByRole('navigation', { name: 'אזור החוקר' })).toBeTruthy();
  });
});
