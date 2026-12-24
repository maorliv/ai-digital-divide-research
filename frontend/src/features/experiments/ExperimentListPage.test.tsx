// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { createMemoryRouter } from 'react-router';
import { afterEach, describe, expect, it } from 'vitest';

import { App } from '../../app/App.tsx';
import type { ExperimentSummary } from './api.ts';
import { ExperimentListPage } from './ExperimentListPage.tsx';

afterEach(cleanup);

function renderList(experiments: ExperimentSummary[]) {
  const router = createMemoryRouter(
    [{ path: '/', element: <ExperimentListPage />, loader: () => experiments }],
    { initialEntries: ['/'] },
  );
  render(<App router={router} />);
}

describe('ExperimentListPage', () => {
  it('shows the empty state and the create action', async () => {
    renderList([]);
    expect(await screen.findByText(/אין עדיין ניסויים/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'יצירת ניסוי' })).toBeTruthy();
  });

  it('shows the editability of each experiment as text', async () => {
    renderList([
      { id: 'a', name: 'ניסוי פתוח', frozen: false, updated_at: '2026-01-01T00:00:00Z' },
      { id: 'b', name: 'ניסוי נעול', frozen: true, updated_at: '2026-01-01T00:00:00Z' },
    ]);
    expect(await screen.findByText('ניסוי נעול')).toBeTruthy();
    expect(screen.getByText('ניתן לעריכה')).toBeTruthy();
    expect(screen.getByText('נעול לעריכה (קריאה בלבד)')).toBeTruthy();
  });
});
