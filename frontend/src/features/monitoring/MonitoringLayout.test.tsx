// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as api from './api/monitoringApi.ts';
import type { MonitoringOverview } from './api/monitoringApi.ts';
import { messageCatalog } from './messages.he.ts';
import { monitoringTabRoutes } from './routes.tsx';

vi.mock('./api/monitoringApi.ts');

const sources = import.meta.glob<string>(['./**/*.ts', './**/*.tsx', '!./**/*.test.*'], {
  query: '?raw',
  import: 'default',
  eager: true,
});

function overview(rows: MonitoringOverview['rows']): MonitoringOverview {
  return {
    experiment_id: 'e1',
    release_scope: 'minimum',
    snapshot: { read_marker: '2027-01-05T10:36:05Z', consistency: 'shared_snapshot' },
    sources: [],
    rows,
    summary: { counts: null },
    coverage: { complete: true, affected_sources: [], integrity_warning: false },
    unmatched: [],
    messages: [],
  } as unknown as MonitoringOverview;
}

const rows = [
  {
    participant_id: 'id-104',
    participant_code: '104104',
    path_id: 'p1',
    path_name: { status: 'available', text: 'מסלול א׳' },
    state: { value: 'in_progress', missing_evidence: [], conflicts: [], possible_read_skew: false },
    count: { kind: 'fraction', confirmed: 3, planned: 4 },
    indicators: [],
    inputs: { roster: { status: 'current' } },
  },
  {
    participant_id: 'id-105',
    participant_code: '105105',
    path_id: null,
    path_name: { status: 'not_applicable' },
    state: { value: 'unassigned', missing_evidence: [], conflicts: [], possible_read_skew: false },
    count: { kind: 'dash' },
    indicators: [],
    inputs: { roster: { status: 'current' } },
  },
] as unknown as MonitoringOverview['rows'];

/** Answers as the server does: the response echoes the generation of its own request. */
function echo(data: MonitoringOverview | Promise<MonitoringOverview>) {
  return async (_id: string, _signal?: AbortSignal, generation?: number) => {
    const body = await data;
    return { ...body, snapshot: { ...body.snapshot, request_generation: generation ?? null } };
  };
}

function renderTab() {
  const router = createMemoryRouter(
    [{ path: '/experiments/:experimentId', children: monitoringTabRoutes }],
    { initialEntries: ['/experiments/e1/monitoring'] },
  );
  render(<RouterProvider router={router} />);
  return router;
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('Monitoring roster page', () => {
  it('shows the four fields, the no-path marker, the dash and the synthetic notice', async () => {
    vi.mocked(api.readMonitoringOverview).mockImplementation(echo(overview(rows)));
    const router = renderTab();

    expect(await screen.findByText('104104')).toBeTruthy();
    expect(screen.getByText('מסלול א׳')).toBeTruthy();
    expect(screen.getByText('ללא מסלול')).toBeTruthy();
    expect(screen.getByLabelText('3 מתוך 4 פעילויות עם הגשה מאושרת').textContent).toBe('3 מתוך 4');
    expect(screen.getByLabelText('אין ספירה: לא הוקצה מסלול').textContent).toBe('—');

    const notice = document.querySelector('[data-message-class="MC-20"]');
    expect(notice?.textContent).toBe(messageCatalog['MC-20']);
    // Participant codes never reach the URL.
    expect(router.state.location.pathname + router.state.location.search).not.toContain('104104');
    expect(vi.mocked(api.readMonitoringOverview)).toHaveBeenCalledTimes(1);
  });

  it('renders no search, sort or filter control and links each code to its detail by id', async () => {
    vi.mocked(api.readMonitoringOverview).mockImplementation(echo(overview(rows)));
    renderTab();
    await screen.findByText('104104');

    expect(screen.queryByRole('searchbox')).toBeNull();
    expect(screen.queryByRole('textbox')).toBeNull();
    expect(screen.queryByRole('combobox')).toBeNull();
    expect(screen.queryByRole('checkbox')).toBeNull();
    expect(document.querySelector('[aria-sort]')).toBeNull();
    // The only button is the manual refresh. The cards are not controls.
    expect(screen.queryAllByRole('button').map((button) => button.textContent)).toEqual(['רענון']);
    const links = screen.queryAllByRole('link').map((link) => link.getAttribute('href'));
    expect(links).toEqual([
      '/experiments/e1/participants',
      '/experiments/e1/monitoring/participants/id-104',
      '/experiments/e1/monitoring/participants/id-105',
    ]);
  });

  it('shows an error with a retry and no empty roster when the read fails', async () => {
    vi.mocked(api.readMonitoringOverview).mockRejectedValue(new Error('boom'));
    renderTab();

    expect(await screen.findByRole('button', { name: 'נסו שוב' })).toBeTruthy();
    expect(screen.queryByText('אין משתתפים בניסוי זה')).toBeNull();
    expect(screen.queryByRole('table')).toBeNull();
  });

  it('treats an unreadable roster as an error and a known empty one as empty', async () => {
    vi.mocked(api.readMonitoringOverview).mockImplementationOnce(echo(overview(null)));
    renderTab();
    expect(await screen.findByRole('button', { name: 'נסו שוב' })).toBeTruthy();
    expect(screen.getByText(messageCatalog['MC-13'])).toBeTruthy();
    cleanup();

    vi.mocked(api.readMonitoringOverview).mockImplementationOnce(echo(overview([])));
    renderTab();
    expect(await screen.findByText('אין משתתפים בניסוי זה')).toBeTruthy();
  });
});

describe('Monitoring feature rules', () => {
  it('registers a monitoring tab and no evaluator route', () => {
    const paths = monitoringTabRoutes.map((route) => route.path);
    expect(paths).toEqual(['monitoring']);
    expect(paths.join(' ')).not.toMatch(/evaluat|judge/i);
  });

  it('never touches the storage API and imports nothing from other features', () => {
    const entries = Object.entries(sources);
    expect(entries.length).toBeGreaterThan(5);
    for (const [file, source] of entries) {
      expect(source, file).not.toMatch(/localStorage|sessionStorage|indexedDB/);
      expect(source, file).not.toMatch(/from '\.\.\/(\.\.\/)*features\//);
      expect(source, file).not.toMatch(/from '\.\.\/\.\.\/(experiments|participants|runtime)\//);
    }
  });

  it('does not touch the Storage API at run time', async () => {
    const spies = [vi.spyOn(Storage.prototype, 'setItem'), vi.spyOn(Storage.prototype, 'getItem')];
    vi.mocked(api.readMonitoringOverview).mockImplementation(echo(overview(rows)));
    renderTab();
    await screen.findByText('104104');
    // React Router keeps its own scroll bookkeeping key. Nothing of this feature uses storage.
    for (const spy of spies) {
      const keys = spy.mock.calls.map((call) => call[0]);
      expect(keys.filter((key) => key !== 'remix-router-transitions')).toEqual([]);
    }
  });
});
