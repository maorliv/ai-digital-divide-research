// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as api from './api/monitoringApi.ts';
import type { MonitoringOverview } from './api/monitoringApi.ts';
import { progressReadFailedText, stateLabels } from './messages.he.ts';
import { formatReadTime } from './model/formatTime.ts';
import { monitoringTabRoutes } from './routes.tsx';

vi.mock('./api/monitoringApi.ts');

const sources = import.meta.glob<string>(['./**/*.ts', './**/*.tsx', '!./**/*.test.*'], {
  query: '?raw',
  import: 'default',
  eager: true,
});

const T1 = '2027-01-05T10:31:40Z';
const T2 = '2027-01-05T10:36:05Z';

function makeRow(id: string, code: string, state: string, reason?: string) {
  return {
    participant_id: id,
    participant_code: code,
    path_id: 'p1',
    path_name: { status: 'available', text: 'מסלול א׳' },
    state: { value: state, reason, missing_evidence: [], conflicts: [], possible_read_skew: false },
    count: { kind: 'fraction', confirmed: 1, planned: 4 },
    indicators: [],
    inputs: {
      roster: { status: 'current' },
      progress: { status: reason ? 'unavailable' : 'current' },
    },
  };
}

function overview(
  experimentId: string,
  marker: string,
  rows: unknown[] | null,
  extra: Partial<Record<string, unknown>> = {},
): MonitoringOverview {
  const counts: Record<string, number> = {
    unassigned: 0,
    not_started: 0,
    in_progress: 0,
    completed: 0,
    ended_without_completion: 0,
    unknown: 0,
  };
  for (const row of (rows ?? []) as { state: { value: string } }[]) {
    counts[row.state.value] += 1;
  }
  return {
    experiment_id: experimentId,
    release_scope: 'minimum',
    snapshot: { read_marker: marker, consistency: 'shared_snapshot' },
    sources: [
      { source: 'roster', status: 'current', read_marker: marker },
      { source: 'progress', status: 'current', read_marker: marker },
    ],
    rows,
    summary: { counts },
    coverage: { complete: true, affected_sources: [], integrity_warning: false },
    unmatched: [],
    messages: [],
    ...extra,
  } as unknown as MonitoringOverview;
}

const sevenRows = [
  makeRow('a', '101', 'unassigned'),
  makeRow('b', '102', 'not_started'),
  makeRow('c', '103', 'in_progress'),
  makeRow('d', '104', 'in_progress'),
  makeRow('e', '105', 'in_progress'),
  makeRow('f', '106', 'completed'),
  makeRow('g', '107', 'unknown'),
];

/** Answers as the server does: the response echoes the generation of its own request. */
function echo(data: MonitoringOverview | Promise<MonitoringOverview>) {
  return async (_id: string, _signal?: AbortSignal, generation?: number) => {
    const body = await data;
    return { ...body, snapshot: { ...body.snapshot, request_generation: generation ?? null } };
  };
}

function renderTab(path = '/experiments/e1/monitoring') {
  const router = createMemoryRouter(
    [{ path: '/experiments/:experimentId', children: monitoringTabRoutes }],
    { initialEntries: [path] },
  );
  render(<RouterProvider router={router} />);
  return router;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const read = () => vi.mocked(api.readMonitoringOverview);
const refreshButton = () => screen.getByRole('button', { name: /רענון|מרענן/ });

afterEach(() => {
  cleanup();
  read().mockReset();
});

describe('Status cards', () => {
  it('shows one card per state, summing to the roster size, with the list labels (MT-1)', async () => {
    read().mockImplementation(echo(overview('e1', T1, sevenRows)));
    renderTab();
    await screen.findByText('101');
    const cards = [...document.querySelectorAll('[data-state-card]')];
    expect(cards).toHaveLength(6);
    const counts = cards.map((card) =>
      Number(card.querySelector('[data-card-count]')?.textContent),
    );
    expect(counts).toEqual([1, 1, 3, 1, 0, 1]);
    expect(counts.reduce((a, b) => a + b, 0)).toBe(sevenRows.length);
    for (const card of cards) {
      expect(card.textContent).toContain(
        stateLabels[card.getAttribute('data-state-card') as 'unknown'],
      );
    }
    expect(document.body.textContent).not.toMatch(/%|סה״כ/);
  });

  it('shows a zero for every state on a known empty experiment', async () => {
    read().mockImplementation(echo(overview('e1', T1, [])));
    renderTab();
    await screen.findByText('אין משתתפים בניסוי זה');
    const counts = [...document.querySelectorAll('[data-card-count]')].map((c) => c.textContent);
    expect(counts).toEqual(['0', '0', '0', '0', '0', '0']);
  });

  it('shows "לא זמין" and no number when the summary is unavailable', async () => {
    read().mockImplementation(echo(overview('e1', T1, sevenRows, { summary: { counts: null } })));
    renderTab();
    await screen.findByText('101');
    const values = [...document.querySelectorAll('[data-card-count]')];
    expect(values).toHaveLength(6);
    for (const value of values) {
      expect(value.textContent).toBe('לא זמין');
    }
  });

  it('follows the server for coverage and integrity and shows no number', async () => {
    read().mockImplementation(
      echo(
        overview('e1', T1, sevenRows, {
          coverage: { complete: false, affected_sources: ['progress'], integrity_warning: true },
        }),
      ),
    );
    renderTab();
    await screen.findByText('101');
    const bar = screen.getByTestId('coverage-bar');
    expect(bar.textContent).toContain('התקדמות');
    expect(bar.querySelector('[data-message-class="MC-22"]')).not.toBeNull();
  });

  it('lists unmatched records as metadata only and names no source for them (12.4)', async () => {
    const record = {
      kind: 'progress',
      activity_id: 'activity-secret',
      submission_id: null,
      experienced: {
        task_variant: { id: 'variant-secret', name: { status: 'available', text: 'גרסה א' } },
      },
      started_at: '2027-01-05T10:00:00Z',
      duration_ms: 61000,
    };
    read().mockImplementation(
      echo(
        overview('e1', T1, sevenRows, {
          unmatched: [record],
          coverage: { complete: false, affected_sources: [], integrity_warning: false },
        }),
      ),
    );
    renderTab();
    const section = await screen.findByRole('region', { name: 'רשומות שלא הותאמו' });
    expect(section.querySelector('[data-message-class="MC-24"]')).not.toBeNull();
    expect(section.textContent).toContain('גרסה א');
    expect(section.textContent).toContain('12:00:00');
    expect(section.textContent).toContain('61000');
    expect(section.textContent).not.toContain('secret');
    expect(screen.getByTestId('coverage-bar').textContent).toBe('הכיסוי חלקי.');
  });

  it('shows no unmatched section when there is no such record', async () => {
    read().mockImplementation(echo(overview('e1', T1, sevenRows)));
    renderTab();
    await screen.findByText('101');
    expect(screen.queryByText('רשומות שלא הותאמו')).toBeNull();
  });

  it('shows no coverage bar when the server reports complete coverage', async () => {
    read().mockImplementation(echo(overview('e1', T1, sevenRows)));
    renderTab();
    await screen.findByText('101');
    expect(screen.queryByTestId('coverage-bar')).toBeNull();
  });
});

describe('Freshness, refresh and partial failure', () => {
  it('shows the server update time and that the view does not update by itself', async () => {
    read().mockImplementation(echo(overview('e1', T1, sevenRows)));
    renderTab();
    await screen.findByText('101');
    expect(document.body.textContent).toContain(formatReadTime(T1));
    expect(document.body.textContent).toContain('אינה מתעדכנת מעצמה');
  });

  it('sends one request for a double press and keeps focus on the control', async () => {
    const second = deferred<MonitoringOverview>();
    read()
      .mockImplementationOnce(echo(overview('e1', T1, sevenRows)))
      .mockImplementationOnce(echo(second.promise));
    renderTab();
    await screen.findByText('101');
    const button = refreshButton();
    button.focus();
    fireEvent.click(button);
    fireEvent.click(button);
    expect(read()).toHaveBeenCalledTimes(2);
    expect(document.activeElement).toBe(refreshButton());
    expect(refreshButton().getAttribute('aria-disabled')).toBe('true');
    await act(async () => second.resolve(overview('e1', T2, sevenRows)));
    await waitFor(() => expect(document.body.textContent).toContain(formatReadTime(T2)));
    expect(read()).toHaveBeenCalledTimes(2);
  });

  it('applies only the newest result and ignores a response that was aborted', async () => {
    const first = deferred<MonitoringOverview>();
    read()
      .mockImplementationOnce(echo(first.promise))
      .mockImplementation(echo(overview('e2', T2, sevenRows)));
    const router = renderTab();
    await router.navigate('/experiments/e2/monitoring');
    // The late answer of the earlier experiment is dropped.
    await act(async () => first.resolve(overview('e1', T1, [makeRow('x', 'OLD', 'completed')])));
    expect(screen.queryByText('OLD')).toBeNull();
  });

  it('keeps the earlier data as stale with its original time and a retry after a failed refresh', async () => {
    read()
      .mockImplementationOnce(echo(overview('e1', T1, sevenRows)))
      .mockRejectedValueOnce(new Error('network'))
      .mockRejectedValueOnce(new Error('network'));
    renderTab();
    await screen.findByText('101');
    fireEvent.click(refreshButton());
    const notice = await waitFor(() => {
      const node = document.querySelector('[data-message-class="MC-6"]');
      expect(node).not.toBeNull();
      return node as Element;
    });
    expect(notice.textContent).toContain(formatReadTime(T1));
    expect(screen.getByText('101')).toBeTruthy();
    expect(document.querySelectorAll('[data-portion="stale"]').length).toBeGreaterThan(0);
    // A second failed refresh keeps the original time.
    fireEvent.click(screen.getByRole('button', { name: 'נסו שוב' }));
    await waitFor(() => expect(read()).toHaveBeenCalledTimes(3));
    await waitFor(() =>
      expect(document.querySelector('[data-message-class="MC-6"]')?.textContent).toContain(
        formatReadTime(T1),
      ),
    );
  });

  it('rejects a response that echoes another generation and keeps the retained data (11.10)', async () => {
    const late = overview('e1', T2, [makeRow('x', 'LATE', 'completed')]);
    read()
      .mockImplementationOnce(echo(overview('e1', T1, sevenRows)))
      .mockResolvedValueOnce({ ...late, snapshot: { ...late.snapshot, request_generation: 1 } });
    renderTab();
    await screen.findByText('101');
    fireEvent.click(refreshButton());
    await waitFor(() =>
      expect(document.querySelector('[data-message-class="MC-6"]')?.textContent).toContain(
        formatReadTime(T1),
      ),
    );
    expect(screen.queryByText('LATE')).toBeNull();
    expect(screen.getByText('101')).toBeTruthy();
  });

  it('shows an error with a retry and no empty data when nothing was retained, and keeps focus', async () => {
    const second = deferred<MonitoringOverview>();
    read().mockRejectedValueOnce(new Error('network')).mockImplementationOnce(echo(second.promise));
    renderTab();
    const retry = await screen.findByRole('button', { name: 'נסו שוב' });
    expect(screen.queryByRole('table')).toBeNull();
    expect(screen.queryByText('אין משתתפים בניסוי זה')).toBeNull();
    retry.focus();
    fireEvent.click(retry);
    await waitFor(() => expect(screen.queryByRole('button', { name: 'נסו שוב' })).toBeNull());
    expect(document.activeElement).not.toBe(document.body);
    await act(async () => second.resolve(overview('e1', T1, sevenRows)));
    expect(await screen.findByText('101')).toBeTruthy();
    expect(document.activeElement).not.toBe(document.body);
  });

  it('keeps focus when the stale notice disappears after a successful retry', async () => {
    read()
      .mockImplementationOnce(echo(overview('e1', T1, sevenRows)))
      .mockRejectedValueOnce(new Error('network'))
      .mockImplementationOnce(echo(overview('e1', T2, sevenRows)));
    renderTab();
    await screen.findByText('101');
    fireEvent.click(refreshButton());
    const retry = await screen.findByRole('button', { name: 'נסו שוב' });
    retry.focus();
    fireEvent.click(retry);
    await waitFor(() => expect(document.querySelector('[data-message-class="MC-6"]')).toBeNull());
    expect(screen.queryByRole('button', { name: 'נסו שוב' })).toBeNull();
    expect(document.activeElement).not.toBe(document.body);
  });

  it('labels a source that failed as unavailable, not as stale, with its own time', async () => {
    read().mockImplementation(
      echo(
        overview('e1', T1, sevenRows, {
          sources: [
            { source: 'roster', status: 'current', read_marker: T1 },
            { source: 'progress', status: 'unavailable' },
          ],
        }),
      ),
    );
    renderTab();
    await screen.findByText('101');
    const roster = document.querySelector('[data-source="roster"]') as HTMLElement;
    const progress = document.querySelector('[data-source="progress"]') as HTMLElement;
    expect(roster.getAttribute('data-portion')).toBe('current');
    expect(roster.textContent).toContain(formatReadTime(T1));
    expect(progress.getAttribute('data-portion')).toBe('unavailable');
  });

  it('shows the earlier state beside the unknown one with its original time (DG-14, MT-4)', async () => {
    const failedRows = [makeRow('c', '103', 'unknown', 'progress_read_failed')];
    read()
      .mockImplementationOnce(echo(overview('e1', T1, [makeRow('c', '103', 'in_progress')])))
      .mockImplementationOnce(echo(overview('e1', T2, failedRows)))
      .mockImplementationOnce(echo(overview('e1', '2027-01-05T10:40:00Z', failedRows)));
    renderTab();
    await screen.findByText('103');
    fireEvent.click(refreshButton());
    const row = (
      await screen.findByText(stateLabels.unknown, { selector: 'span[data-state]' })
    ).closest('tr') as HTMLElement;
    const earlier = await within(row).findByText(/קודם:/);
    expect(earlier.textContent).toContain(stateLabels.in_progress);
    // The earlier state is read from the progress input of the first response, here the snapshot.
    expect(earlier.textContent).toContain(formatReadTime(T1));
    expect(within(row).getByText(progressReadFailedText)).toBeTruthy();
    await waitFor(() => expect(refreshButton().getAttribute('aria-disabled')).not.toBe('true'));
    fireEvent.click(refreshButton());
    await waitFor(() => expect(read()).toHaveBeenCalledTimes(3));
    await waitFor(() =>
      expect(document.body.textContent).toContain(formatReadTime('2027-01-05T10:40:00Z')),
    );
    expect(within(row).getByText(/קודם:/).textContent).toContain(formatReadTime(T1));
    // The unknown state is counted as unknown and never as the earlier state.
    expect(
      document.querySelector('[data-state-card="in_progress"] [data-card-count]')?.textContent,
    ).toBe('0');
  });

  it('keeps the earlier state when refresh is pressed as soon as the first rows show', async () => {
    const failedRows = [makeRow('c', '103', 'unknown', 'progress_read_failed')];
    read()
      .mockImplementationOnce(echo(overview('e1', T1, [makeRow('c', '103', 'in_progress')])))
      .mockImplementationOnce(echo(overview('e1', T2, failedRows)));
    // The observer runs right after the commit, before React runs passive effects.
    let pressed = false;
    const observer = new MutationObserver(() => {
      if (!pressed && screen.queryByText('103')) {
        pressed = true;
        refreshButton().click();
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    renderTab();
    const earlier = await screen.findByText(/קודם:/);
    observer.disconnect();
    expect(earlier.textContent).toContain(stateLabels.in_progress);
    expect(earlier.textContent).toContain(formatReadTime(T1));
  });

  it('never shows the previous experiment data after a change of experiment (MT-6)', async () => {
    const e2 = deferred<MonitoringOverview>();
    read()
      .mockImplementationOnce(echo(overview('e1', T1, [makeRow('a', 'ONLY-E1', 'completed')])))
      .mockImplementationOnce(echo(e2.promise));
    const router = renderTab();
    await screen.findByText('ONLY-E1');
    await router.navigate('/experiments/e2/monitoring');
    await waitFor(() => expect(screen.queryByText('ONLY-E1')).toBeNull());
    await act(async () => e2.resolve(overview('e2', T2, [makeRow('b', 'ONLY-E2', 'completed')])));
    expect(await screen.findByText('ONLY-E2')).toBeTruthy();
    expect(screen.queryByText('ONLY-E1')).toBeNull();
  });

  it('does not repeat the read when the router revalidates the shell loader', async () => {
    read().mockImplementation(echo(overview('e1', T1, sevenRows)));
    const router = renderTab();
    await screen.findByText('101');
    await act(async () => {
      await router.revalidate();
    });
    expect(read()).toHaveBeenCalledTimes(1);
  });

  it('has no timer, polling or background refresh in the source', () => {
    for (const [file, source] of Object.entries(sources)) {
      expect(source, file).not.toMatch(
        /setInterval|setTimeout|requestIdleCallback|visibilitychange/,
      );
    }
  });
});
