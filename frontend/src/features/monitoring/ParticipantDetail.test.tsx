// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../shared/api/index.ts';
import * as api from './api/monitoringApi.ts';
import type { MonitoringOverview, ParticipantDetail } from './api/monitoringApi.ts';
import { messageCatalog } from './messages.he.ts';
import { monitoringTabRoutes } from './routes.tsx';

vi.mock('./api/monitoringApi.ts');

const name = (text: string) => ({ status: 'available', text });
const namedId = (id: string, text: string) => ({ id, name: name(text) });

function planned(task: string) {
  return {
    task: namedId('t', task),
    task_variant: namedId('v', `גרסה ${task}`),
    condition: namedId('c', 'תנאי מתוכנן'),
    ai_access_allowed: true,
  };
}

function timing(overrides: Record<string, unknown> = {}) {
  return {
    marker: 'yet_to_start',
    values: [],
    durations_differ: false,
    time_zone: 'UTC',
    ...overrides,
  };
}

function occurrence(id: string, position: number, overrides: Record<string, unknown> = {}) {
  return {
    activity_id: id,
    position,
    planned: planned(`משימה ${position}`),
    experienced: null,
    status: 'not_started',
    timing: timing(),
    submissions: [],
    submissions_state: 'none_recorded',
    partial_output: null,
    partial_output_state: 'none_recorded',
    technical_failure: false,
    permission: { status: 'allowed', chat_available: false },
    inputs: {},
    ...overrides,
  };
}

function submission(raw: string, overrides: Record<string, unknown> = {}) {
  return {
    submission_id: 'sub-1',
    submitted_at: '2027-01-05T10:36:05.123456Z',
    duration_ms: 456500,
    raw_output: raw,
    repeated: false,
    ...overrides,
  };
}

const row = {
  participant_id: 'id-104',
  participant_code: '104104',
  path_id: 'p1',
  path_name: name('מסלול א׳'),
  state: { value: 'in_progress', missing_evidence: [], conflicts: [], possible_read_skew: false },
  count: { kind: 'fraction', confirmed: 1, planned: 4 },
  indicators: [],
  inputs: {},
};

function detail(overrides: Record<string, unknown> = {}): ParticipantDetail {
  return {
    experiment_id: 'e1',
    participant_id: 'id-104',
    release_scope: 'minimum',
    snapshot: { read_marker: '2027-01-05T10:36:05Z', consistency: 'shared_snapshot' },
    sources: [],
    participant: row,
    plan: { status: 'resolved', reference_source: 'assignment' },
    occurrences: [
      occurrence('a1', 1, {
        status: 'completed',
        submissions_state: 'present',
        submissions: [submission('תשובה ראשונה')],
      }),
      occurrence('a2', 2, {
        status: 'in_progress',
        timing: timing({ marker: 'measurement_in_progress' }),
      }),
      occurrence('a3', 3),
      occurrence('a4', 4),
    ],
    mismatched_submissions: [],
    submitted_without_plan: [],
    coverage: { complete: true, affected_sources: [], integrity_warning: false },
    messages: [],
    ...overrides,
  } as unknown as ParticipantDetail;
}

/** Answers as the server does: the response echoes the generation of its own request. */
function echoDetail(body: ParticipantDetail) {
  return async (_e: string, _p: string, _s?: AbortSignal, generation?: number) => ({
    ...body,
    snapshot: { ...body.snapshot, request_generation: generation ?? null },
  });
}

function overview(): MonitoringOverview {
  return {
    experiment_id: 'e1',
    release_scope: 'minimum',
    snapshot: { read_marker: '2027-01-05T10:36:05Z', consistency: 'shared_snapshot' },
    sources: [],
    rows: [row],
    summary: { counts: null },
    coverage: { complete: true, affected_sources: [], integrity_warning: false },
    unmatched: [],
    messages: [],
  } as unknown as MonitoringOverview;
}

function renderAt(path: string) {
  const router = createMemoryRouter(
    [{ path: '/experiments/:experimentId', children: monitoringTabRoutes }],
    { initialEntries: [path] },
  );
  render(<RouterProvider router={router} />);
  return router;
}

const detailPath = '/experiments/e1/monitoring/participants/id-104';

function mockDetail(body: ParticipantDetail) {
  vi.mocked(api.readParticipantDetail).mockImplementation(echoDetail(body));
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('Participant detail occurrences', () => {
  it('lists every planned occurrence in plan order and selects the one in progress', async () => {
    mockDetail(detail());
    renderAt(detailPath);

    const list = await screen.findByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' });
    const items = within(list).getAllByRole('listitem');
    expect(items.map((item) => item.textContent)).toEqual([
      '1. משימה 1הושלמה',
      '2. משימה 2בביצוע',
      '3. משימה 3טרם התחילה',
      '4. משימה 4טרם התחילה',
    ]);
    expect(
      within(list)
        .getByRole('button', { name: /משימה 2/ })
        .getAttribute('aria-current'),
    ).toBe('true');
    // A deep link reads the detail only, with no roster read and no history read.
    expect(vi.mocked(api.readParticipantDetail)).toHaveBeenCalledTimes(1);
    expect(vi.mocked(api.readMonitoringOverview)).not.toHaveBeenCalled();
  });

  it('shows the planned and experienced configuration apart and the permission as assigned', async () => {
    const experienced = {
      task_variant: namedId('v2', 'גרסה שנחוותה'),
      condition: namedId('c2', 'תנאי שנחווה'),
      definition_ref: 'def-2',
    };
    mockDetail(
      detail({
        occurrences: [occurrence('a1', 1, { status: 'in_progress', experienced })],
      }),
    );
    renderAt(detailPath);

    const plannedBlock = await screen.findByRole('region', { name: 'תצורה מתוכננת' });
    const experiencedBlock = screen.getByRole('region', { name: 'תצורה שנחוותה' });
    expect(plannedBlock.textContent).toContain('תנאי מתוכנן');
    expect(plannedBlock.textContent).not.toContain('תנאי שנחווה');
    expect(experiencedBlock.textContent).toContain('תנאי שנחווה');
    expect(experiencedBlock.textContent).not.toContain('תנאי מתוכנן');
    expect(document.querySelector('[data-permission]')?.textContent).toBe('הרשאת AI שהוקצתה: מותר');
    // The chat is stated as unavailable even where the permission is true.
    expect(document.querySelector('[data-message-class="MC-5"]')?.textContent).toBe(
      messageCatalog['MC-5'],
    );
    expect(screen.queryByText(/לא נעשה שימוש/)).toBeNull();
  });

  it('shows a future occurrence with its plan, no measurement and no output', async () => {
    mockDetail(detail());
    renderAt(detailPath);
    fireEvent.click(await screen.findByRole('button', { name: /משימה 3/ }));

    expect(screen.getByText('המדידה טרם החלה')).toBeTruthy();
    expect(screen.getByText('לא תועד פלט')).toBeTruthy();
    expect(screen.getByRole('region', { name: 'תצורה מתוכננת' })).toBeTruthy();
    expect(screen.getByText('לא נרשמה תצורה שנחוותה.')).toBeTruthy();
  });

  it('states that submitted occurrences are not validated against an unavailable plan', async () => {
    mockDetail(
      detail({
        plan: { status: 'unavailable', cause: 'provider_error' },
        occurrences: null,
        submitted_without_plan: [
          { activity_id: 'x', submission: submission('הוגש'), experienced: {} },
        ],
      }),
    );
    renderAt(detailPath);

    const section = await screen.findByRole('region', { name: 'הוגשו ללא תוכנית' });
    expect(section.querySelector('[data-message-class="MC-9"]')?.textContent).toBe(
      messageCatalog['MC-9'],
    );
    expect(within(section).getByText('הוגש')).toBeTruthy();
    expect(screen.queryByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' })).toBeNull();
  });

  it('separates mismatched submissions and shows no excluded count', async () => {
    mockDetail(
      detail({
        mismatched_submissions: [
          { activity_id: 'x', submission: submission('שונה'), experienced: {} },
        ],
        coverage: { complete: false, affected_sources: [], integrity_warning: true },
      }),
    );
    renderAt(detailPath);

    const section = await screen.findByRole('region', { name: 'הגשות שאינן תואמות לתוכנית' });
    expect(section.querySelector('[data-message-class="MC-23"]')).toBeTruthy();
    expect(document.querySelector('[data-message-class="MC-22"]')?.textContent).toBe(
      messageCatalog['MC-22'],
    );
  });
});

describe('Participant detail output', () => {
  const raw = '<script>alert(1)</script>\n  שלום hello <b>bold</b>\n\n&amp; end';

  it('renders an answer as plain text with its line breaks and no markup', async () => {
    mockDetail(
      detail({
        occurrences: [
          occurrence('a1', 1, {
            status: 'completed',
            submissions_state: 'present',
            submissions: [submission(raw)],
          }),
        ],
      }),
    );
    renderAt(detailPath);

    const region = await screen.findByRole('region', { name: 'תוכן הפלט כטקסט פשוט' });
    expect(region.textContent).toBe(raw);
    expect(region.children).toHaveLength(0);
    expect(region.getAttribute('tabindex')).toBe('0');
    expect(region.getAttribute('dir')).toBe('auto');
    expect(document.querySelector('script')).toBeNull();
    expect(screen.getByText(/הגשה מאושרת/).textContent).toBe('הגשה מאושרת');
    expect(document.body.textContent).toContain('sub-1');
    expect(document.body.textContent).toContain('12:36:05.123456 (שעון ישראל, UTC+2)');
  });

  it('labels a partial text as not a submission, and shows both when both exist', async () => {
    mockDetail(
      detail({
        occurrences: [
          occurrence('a1', 1, {
            status: 'in_progress',
            submissions_state: 'present',
            submissions: [submission('סופי')],
            partial_output_state: 'present',
            partial_output: { text: 'טיוטה' },
          }),
        ],
      }),
    );
    renderAt(detailPath);

    await screen.findByText('סופי');
    expect(screen.getByText('טיוטה')).toBeTruthy();
    const partial = document.querySelector('[data-output-kind="partial"]');
    expect(partial?.querySelector('[data-message-class="MC-10"]')).toBeTruthy();
    expect(partial?.textContent).not.toContain('הגשה מאושרת');
    expect(document.querySelectorAll('[data-output-kind="submission"]')).toHaveLength(1);
    expect(document.querySelector('[data-message-class="MC-11"]')).toBeTruthy();
  });

  it('tells an unavailable output from no output recorded', async () => {
    mockDetail(
      detail({
        occurrences: [occurrence('a1', 1, { submissions_state: 'unavailable' })],
      }),
    );
    renderAt(detailPath);

    await screen.findByRole('region', { name: 'פלט' });
    expect(document.querySelector('[data-message-class="MC-7"]')).toBeTruthy();
    expect(screen.queryByText('לא תועד פלט')).toBeNull();
  });
});

describe('Participant detail timing', () => {
  function timed(values: unknown[], overrides: Record<string, unknown> = {}) {
    return detail({
      occurrences: [
        occurrence('a1', 1, {
          status: 'completed',
          timing: timing({ marker: 'values', values, ...overrides }),
        }),
      ],
    });
  }
  const value = (field: string, v: string | number, source: string, extra = {}) => ({
    field,
    value: v,
    source,
    unit: typeof v === 'number' ? 'ms' : 'iso8601_utc',
    invalid: false,
    ...extra,
  });

  it('shows times with the zone and source, a zero as zero and a lossless duration', async () => {
    mockDetail(
      timed([
        value('started_at', '2027-01-05T10:36:05.000Z', 'get_progress'),
        value('duration_ms', 456500, 'get_progress'),
        value('duration_ms', 0, 'list_submissions'),
      ]),
    );
    renderAt(detailPath);

    const block = await screen.findByRole('region', { name: 'מדידת זמן' });
    expect(block.textContent).toContain('12:36:05.000 (שעון ישראל, UTC+2)');
    expect(block.textContent).toContain('UTC: 2027-01-05T10:36:05.000Z');
    expect(block.textContent).toContain('456500 מילישניות (07:36.500)');
    expect(block.textContent).toContain('0 מילישניות, נמדד');
    expect(block.textContent).toContain('get_progress');
    expect(block.textContent).toContain('list_submissions');
  });

  it('shows a negative duration unchanged with the invalid marker and both differing values', async () => {
    mockDetail(
      timed(
        [
          value('duration_ms', -5, 'get_progress', { invalid: true }),
          value('duration_ms', 1200, 'list_submissions'),
        ],
        { durations_differ: true },
      ),
    );
    renderAt(detailPath);

    const block = await screen.findByRole('region', { name: 'מדידת זמן' });
    expect(block.textContent).toContain('-5 מילישניות');
    expect(block.textContent).toContain('ערך לא תקין');
    expect(block.textContent).toContain('1200 מילישניות (00:01.200)');
    expect(block.textContent).toContain('ערכי המשך שונים');
    expect(block.querySelector('[data-message-class="MC-18"]')).toBeTruthy();
  });

  it('states an unavailable value with its cause and a measurement in progress without a clock', async () => {
    mockDetail(
      detail({
        occurrences: [
          occurrence('a1', 1, {
            timing: timing({ marker: 'unavailable', cause: 'provider_error' }),
          }),
        ],
      }),
    );
    renderAt(detailPath);
    expect(await screen.findByText('לא זמין. סיבה: provider_error')).toBeTruthy();
    cleanup();

    mockDetail(
      detail({
        occurrences: [
          occurrence('a1', 1, {
            status: 'in_progress',
            timing: timing({ marker: 'measurement_in_progress' }),
          }),
        ],
      }),
    );
    renderAt(detailPath);
    expect(await screen.findByText('מדידה מתנהלת. אין שעון חי')).toBeTruthy();
  });
});

describe('Participant detail reads and navigation', () => {
  it('shows the not-found page for an unknown or foreign participant', async () => {
    vi.mocked(api.readParticipantDetail).mockRejectedValue(
      new ApiError({
        kind: 'http',
        status: 404,
        detail: { code: 'participant_not_in_experiment' },
      }),
    );
    renderAt(detailPath);

    expect(await screen.findByText('המשתתף לא נמצא בניסוי זה')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'חזרה לרשימה' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'נסו שוב' })).toBeNull();
  });

  it('shows a failed read as an error with a retry, never as not found', async () => {
    vi.mocked(api.readParticipantDetail).mockRejectedValue(new Error('boom'));
    renderAt(detailPath);

    expect(await screen.findByRole('button', { name: 'נסו שוב' })).toBeTruthy();
    expect(screen.queryByText('המשתתף לא נמצא בניסוי זה')).toBeNull();
    expect(screen.queryByRole('list')).toBeNull();
  });

  it('rejects a response of another participant', async () => {
    mockDetail(detail({ participant_id: 'other' }));
    renderAt(detailPath);

    expect(await screen.findByRole('button', { name: 'נסו שוב' })).toBeTruthy();
    expect(screen.queryByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' })).toBeNull();
  });

  it('keeps the earlier detail as stale when a refresh fails', async () => {
    mockDetail(detail());
    renderAt(detailPath);
    await screen.findByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' });

    vi.mocked(api.readParticipantDetail).mockRejectedValue(new Error('boom'));
    fireEvent.click(screen.getByRole('button', { name: 'רענון' }));

    expect(await screen.findByText(/הרענון האחרון נכשל/)).toBeTruthy();
    expect(screen.getByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' })).toBeTruthy();
  });

  it('never words an unread experienced configuration as not recorded', async () => {
    mockDetail(
      detail({
        occurrences: [occurrence('a1', 1, { inputs: { progress: { status: 'unavailable' } } })],
      }),
    );
    renderAt(detailPath);

    expect(await screen.findByText('התצורה שנחוותה לא נקראה בגלל בעיית קריאה.')).toBeTruthy();
    expect(screen.queryByText('לא נרשמה תצורה שנחוותה.')).toBeNull();
  });

  it('drops the earlier detail when a refresh says the participant is not in the experiment', async () => {
    mockDetail(detail());
    renderAt(detailPath);
    await screen.findByText('104104');

    vi.mocked(api.readParticipantDetail).mockRejectedValue(
      new ApiError({
        kind: 'http',
        status: 404,
        detail: { code: 'participant_not_in_experiment' },
      }),
    );
    const refresh = screen.getByRole('button', { name: 'רענון' });
    refresh.focus();
    fireEvent.click(refresh);

    expect(await screen.findByText('המשתתף לא נמצא בניסוי זה')).toBeTruthy();
    expect(screen.queryByText('104104')).toBeNull();
    expect(document.activeElement).not.toBe(document.body);
  });

  it('moves focus in the same commit that shows the not-found page', async () => {
    mockDetail(detail());
    renderAt(detailPath);
    await screen.findByText('104104');
    vi.mocked(api.readParticipantDetail).mockRejectedValue(
      new ApiError({
        kind: 'http',
        status: 404,
        detail: { code: 'participant_not_in_experiment' },
      }),
    );
    // The observer runs right after the commit, before React runs passive effects.
    let focusedAtCommit: Element | null = null;
    const observer = new MutationObserver(() => {
      if (!focusedAtCommit && document.querySelector('[data-not-found]')) {
        focusedAtCommit = document.activeElement;
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    const refresh = screen.getByRole('button', { name: 'רענון' });
    refresh.focus();
    fireEvent.click(refresh);

    await waitFor(() => expect(focusedAtCommit).not.toBeNull());
    observer.disconnect();
    expect(focusedAtCommit).not.toBe(document.body);
  });

  it('shows the earlier state beside unknown in the header when the progress read fails', async () => {
    mockDetail(detail());
    renderAt(detailPath);
    await screen.findByText('104104');
    expect(document.querySelector('[data-earlier-state]')).toBeNull();

    mockDetail(
      detail({
        snapshot: { read_marker: '2027-01-05T10:50:00Z', consistency: 'shared_snapshot' },
        participant: {
          ...row,
          state: { ...row.state, value: 'unknown', reason: 'progress_read_failed' },
        },
      }),
    );
    fireEvent.click(screen.getByRole('button', { name: 'רענון' }));

    await waitFor(() =>
      expect(document.querySelector('[data-earlier-state]')?.textContent).toContain('12:36:05'),
    );
    expect(document.querySelector('[data-earlier-state]')?.textContent).toContain('בביצוע');
    expect(document.querySelector('[data-state]')?.getAttribute('data-state')).toBe('unknown');
  });

  it('opens the detail from the ?participant= deep link without reading the roster', async () => {
    mockDetail(detail());
    const router = renderAt('/experiments/e1/monitoring?participant=id-104');

    expect(await screen.findByText('104104')).toBeTruthy();
    expect(router.state.location.pathname).toBe(detailPath);
    expect(router.state.location.search).toBe('');
    expect(vi.mocked(api.readMonitoringOverview)).not.toHaveBeenCalled();
  });

  it('opens from the list by id and returns to it without a new roster read', async () => {
    vi.mocked(api.readMonitoringOverview).mockImplementation(async (_id, _signal, generation) => {
      const body = overview();
      return { ...body, snapshot: { ...body.snapshot, request_generation: generation ?? null } };
    });
    mockDetail(detail());
    const router = renderAt('/experiments/e1/monitoring');

    const link = await screen.findByRole('link', { name: '104104' });
    link.focus();
    fireEvent.click(link);
    await screen.findByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' });
    expect(router.state.location.pathname).toBe(detailPath);
    expect(router.state.location.pathname + router.state.location.search).not.toContain('104104');
    // The list is hidden while the detail shows.
    expect(screen.queryByRole('table')).toBeNull();
    expect(document.activeElement?.tagName).toBe('H2');

    fireEvent.click(screen.getByRole('link', { name: 'חזרה לרשימה' }));
    expect(await screen.findByRole('table')).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByRole('link', { name: '104104' }));
    expect(router.state.location.pathname).toBe('/experiments/e1/monitoring');
    expect(vi.mocked(api.readMonitoringOverview)).toHaveBeenCalledTimes(1);
    expect(vi.mocked(api.readParticipantDetail)).toHaveBeenCalledTimes(1);
  });

  it('moves focus to the detail heading when an activity is chosen on a narrow screen', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: true,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
    }));
    try {
      mockDetail(detail());
      renderAt(detailPath);
      fireEvent.click(await screen.findByRole('button', { name: /משימה 3/ }));

      const heading = screen.getByRole('heading', { name: '3. משימה 3' });
      expect(document.activeElement).toBe(heading);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('does not touch the Storage API at run time', async () => {
    const spies = [vi.spyOn(Storage.prototype, 'setItem'), vi.spyOn(Storage.prototype, 'getItem')];
    mockDetail(detail());
    renderAt(detailPath);
    await screen.findByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' });
    for (const spy of spies) {
      const keys = spy.mock.calls.map((call) => call[0]);
      expect(keys.filter((key) => key !== 'remix-router-transitions')).toEqual([]);
    }
  });
});
