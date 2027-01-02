// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../shared/api/index.ts';
import * as api from './api/monitoringApi.ts';
import type { ParticipantDetail, ParticipantHistory } from './api/monitoringApi.ts';
import { messageCatalog } from './messages.he.ts';
import { monitoringTabRoutes } from './routes.tsx';

vi.mock('./api/monitoringApi.ts');

const name = (text: string) => ({ status: 'available', text });
const namedId = (id: string, text: string) => ({ id, name: name(text) });

function occurrence(id: string, position: number, allowed = true) {
  return {
    activity_id: id,
    position,
    planned: {
      task: namedId('t', `משימה ${position}`),
      task_variant: namedId('v', 'גרסה'),
      condition: namedId('c', 'תנאי'),
      ai_access_allowed: allowed,
    },
    experienced: null,
    status: 'in_progress',
    timing: { marker: 'yet_to_start', values: [], durations_differ: false, time_zone: 'UTC' },
    submissions: [],
    submissions_state: 'none_recorded',
    partial_output: null,
    partial_output_state: 'none_recorded',
    technical_failure: false,
    permission: { status: allowed ? 'allowed' : 'not_allowed', chat_available: true },
    inputs: {},
  };
}

function detail(scope: 'minimum' | 'full'): ParticipantDetail {
  return {
    experiment_id: 'e1',
    participant_id: 'id-104',
    release_scope: scope,
    snapshot: { read_marker: '2027-01-05T10:36:05Z', consistency: 'shared_snapshot' },
    sources: [],
    participant: {
      participant_id: 'id-104',
      participant_code: '104104',
      path_id: 'p1',
      path_name: name('מסלול א׳'),
      state: {
        value: 'in_progress',
        missing_evidence: [],
        conflicts: [],
        possible_read_skew: false,
      },
      count: { kind: 'fraction', confirmed: 0, planned: 2 },
      indicators: [],
      inputs: {},
    },
    plan: { status: 'resolved', reference_source: 'assignment' },
    occurrences: [occurrence('a1', 1), occurrence('a2', 2, false)],
    mismatched_submissions: [],
    submitted_without_plan: [],
    coverage: { complete: true, affected_sources: [], integrity_warning: false },
    messages: [],
  } as unknown as ParticipantDetail;
}

function message(
  sequence: number,
  sender: 'participant' | 'assistant',
  content: string,
  extra = {},
) {
  return {
    interaction_id: `i-${sequence}`,
    sequence,
    sender,
    content,
    created_at: '2027-01-05T10:30:00Z',
    unanswered: false,
    ...extra,
  };
}

function group(id: string, position: number, overrides: Record<string, unknown> = {}) {
  return {
    activity_id: id,
    position,
    verification: 'verified',
    read_status: 'succeeded',
    reason: null,
    message_class: 'MC-3',
    message_count: 0,
    messages: [],
    ...overrides,
  };
}

function history(overrides: Record<string, unknown> = {}): ParticipantHistory {
  return {
    experiment_id: 'e1',
    participant_id: 'id-104',
    release_scope: 'full',
    snapshot: { read_marker: '2027-01-05T10:36:05Z', consistency: 'shared_snapshot' },
    sources: [],
    participant_verified: true,
    occurrences: [group('a1', 1), group('a2', 2)],
    unmatched_messages: [],
    integrity_warning: false,
    messages: [],
    ...overrides,
  } as unknown as ParticipantHistory;
}

function mockLoads(scope: 'minimum' | 'full', body?: ParticipantHistory | Error) {
  const d = detail(scope);
  vi.mocked(api.readParticipantDetail).mockImplementation(async (_e, _p, _s, generation) => ({
    ...d,
    snapshot: { ...d.snapshot, request_generation: generation ?? null },
  }));
  vi.mocked(api.readParticipantHistory).mockImplementation(async (_e, _p, _s, generation) => {
    if (body instanceof Error) {
      throw body;
    }
    const h = body ?? history();
    return { ...h, snapshot: { ...h.snapshot, request_generation: generation ?? null } };
  });
}

function renderDetail() {
  const router = createMemoryRouter(
    [{ path: '/experiments/:experimentId', children: monitoringTabRoutes }],
    { initialEntries: ['/experiments/e1/monitoring/participants/id-104'] },
  );
  render(<RouterProvider router={router} />);
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const historySection = () => screen.findByRole('region', { name: 'היסטוריית שיחה מתועדת' });

describe('Participant history presentation (FT-7, FT-8)', () => {
  it('makes no history request in Minimum V1', async () => {
    mockLoads('minimum');
    renderDetail();
    await screen.findByText(/פרטי משתתף/);
    expect(vi.mocked(api.readParticipantHistory)).not.toHaveBeenCalled();
    expect(screen.queryByRole('region', { name: 'היסטוריית שיחה מתועדת' })).toBeNull();
  });

  it('starts the history load only after the detail returned the full scope', async () => {
    mockLoads('full');
    renderDetail();
    await historySection();
    expect(vi.mocked(api.readParticipantDetail)).toHaveBeenCalledTimes(1);
    // The section commits before the passive effect that starts the history request has run.
    await waitFor(() => expect(vi.mocked(api.readParticipantHistory)).toHaveBeenCalledTimes(1));
    const detailOrder = vi.mocked(api.readParticipantDetail).mock.invocationCallOrder[0];
    const historyOrder = vi.mocked(api.readParticipantHistory).mock.invocationCallOrder[0];
    expect(detailOrder).toBeLessThan(historyOrder ?? 0);
  });

  it('says only that no messages are recorded for a verified empty history', async () => {
    mockLoads('full');
    renderDetail();
    const section = await historySection();
    await waitFor(() =>
      expect(section.querySelectorAll('[data-message-class="MC-3"]')).toHaveLength(2),
    );
    const text = section.textContent ?? '';
    expect(text).toContain(messageCatalog['MC-3']);
    expect(text).not.toMatch(/לא נוסה|לא נעשה|ללא ניסיון|לא התקיים/);
  });

  it('shows the mock disclosure and messages as plain text in order, with permission apart', async () => {
    const markup = '<b>bold</b>\n  two  lines <script>x</script>';
    mockLoads(
      'full',
      history({
        occurrences: [
          group('a1', 1, {
            message_class: 'MC-21',
            message_count: 2,
            messages: [message(1, 'participant', markup), message(2, 'assistant', 'תשובה')],
          }),
          group('a2', 2),
        ],
      }),
    );
    renderDetail();
    const section = await historySection();
    await waitFor(() => expect(section.querySelector('[data-sequence="1"]')).not.toBeNull());
    expect(section.querySelector('[data-message-class="MC-21"]')).not.toBeNull();
    const texts = Array.from(section.querySelectorAll('[data-plain-text]'));
    expect(texts.map((node) => node.textContent)).toEqual([markup, 'תשובה']);
    expect(section.querySelector('script, b')).toBeNull();
    expect(section.textContent).toContain('עוזר (מדומה)');
    // The occurrence without permission is shown as such, beside its own recorded state.
    const second = section.querySelector('[data-activity-id="a2"]') as HTMLElement;
    expect(second.querySelector('[data-permission="not_allowed"]')).not.toBeNull();
  });

  it('states a missing response only where the server flagged it, qualified for the last message', async () => {
    mockLoads(
      'full',
      history({
        occurrences: [
          group('a1', 1, {
            message_class: 'MC-21',
            message_count: 2,
            messages: [
              message(1, 'participant', 'א', { unanswered: true }),
              message(2, 'participant', 'ב', { unanswered: true }),
            ],
          }),
          group('a2', 2, {
            message_class: 'MC-21',
            message_count: 1,
            messages: [message(3, 'participant', 'ג')],
          }),
        ],
      }),
    );
    renderDetail();
    const section = await historySection();
    await waitFor(() => expect(section.querySelectorAll('[data-unanswered]')).toHaveLength(2));
    const flagged = Array.from(section.querySelectorAll('[data-unanswered]'));
    expect(flagged[0]?.textContent).toBe(messageCatalog['MC-1']);
    expect(flagged[1]?.textContent).toContain(messageCatalog['MC-1']);
    expect(flagged[1]?.textContent).toContain('נקרא ב');
    expect(section.textContent).not.toMatch(/נכשל|אבד|התקבל|נקרא על ידי/);
  });

  it('renders long conversations in blocks of 20 with a show-more control', async () => {
    const many = Array.from({ length: 45 }, (_, index) =>
      message(index + 1, 'participant', `m${index + 1}`),
    );
    mockLoads(
      'full',
      history({
        occurrences: [
          group('a1', 1, { message_class: 'MC-21', message_count: 45, messages: many }),
          group('a2', 2),
        ],
      }),
    );
    renderDetail();
    const section = await historySection();
    await waitFor(() => expect(section.querySelectorAll('[data-sequence]')).toHaveLength(20));
    fireEvent.click(within(section).getByRole('button', { name: /הצג עוד \(25\)/ }));
    expect(section.querySelectorAll('[data-sequence]')).toHaveLength(40);
    fireEvent.click(within(section).getByRole('button', { name: /הצג עוד \(5\)/ }));
    expect(section.querySelectorAll('[data-sequence]')).toHaveLength(45);
    expect(within(section).queryByRole('button', { name: /הצג עוד/ })).toBeNull();
  });

  it('words an unverifiable occurrence differently from a failed read', async () => {
    mockLoads(
      'full',
      history({
        occurrences: [
          group('a1', 1, {
            verification: 'not_verifiable',
            message_class: 'MC-4',
            message_count: null,
          }),
          group('a2', 2, { read_status: 'failed', message_class: 'MC-2', message_count: null }),
        ],
      }),
    );
    renderDetail();
    const section = await historySection();
    await waitFor(() =>
      expect(section.querySelector('[data-message-class="MC-4"]')).not.toBeNull(),
    );
    expect(section.querySelector('[data-message-class="MC-2"]')?.textContent).toBe(
      messageCatalog['MC-2'],
    );
    expect(messageCatalog['MC-2']).not.toBe(messageCatalog['MC-4']);
    expect(section.querySelector('[data-message-class="MC-3"]')).toBeNull();
  });

  it('shows a failed history in the conversation area only, with the detail intact (FT-8)', async () => {
    mockLoads(
      'full',
      new ApiError({ kind: 'server', status: 500, code: 'provider_error' } as never),
    );
    renderDetail();
    const section = await historySection();
    await waitFor(() => expect(section.querySelector('[data-history-failed]')).not.toBeNull());
    expect(section.querySelector('[data-message-class="MC-2"]')).not.toBeNull();
    expect(section.querySelector('[data-message-class="MC-3"]')).toBeNull();
    expect(screen.getByText(/פרטי משתתף/)).toBeTruthy();
    expect(document.querySelector('[data-not-found]')).toBeNull();
    expect(screen.getByRole('list', { name: 'רשימת הפעילויות לפי סדר התוכנית' })).toBeTruthy();
    fireEvent.click(within(section).getByRole('button', { name: 'נסו שוב' }));
    await waitFor(() => expect(vi.mocked(api.readParticipantHistory)).toHaveBeenCalledTimes(2));
  });

  it('reads the history again with the page refresh and shows the new messages', async () => {
    mockLoads('full');
    renderDetail();
    const section = await historySection();
    await waitFor(() =>
      expect(section.querySelectorAll('[data-message-class="MC-3"]')).toHaveLength(2),
    );
    mockLoads(
      'full',
      history({
        occurrences: [
          group('a1', 1, {
            message_class: 'MC-21',
            message_count: 1,
            messages: [message(1, 'participant', 'חדש')],
          }),
        ],
      }),
    );
    fireEvent.click(screen.getByRole('button', { name: 'רענון' }));
    await waitFor(() => expect(section.querySelector('[data-sequence="1"]')).not.toBeNull());
    expect(vi.mocked(api.readParticipantHistory)).toHaveBeenCalledTimes(2);
  });

  it('keeps the earlier history marked stale, with a retry, after a failed refresh', async () => {
    mockLoads('full');
    renderDetail();
    const section = await historySection();
    await waitFor(() => expect(section.querySelector('[data-activity-id="a1"]')).not.toBeNull());
    mockLoads('full', new Error('down'));
    fireEvent.click(screen.getByRole('button', { name: 'רענון' }));
    await waitFor(() => expect(section.querySelector('[data-history-stale]')).not.toBeNull());
    expect(section.querySelector('[data-activity-id="a1"]')).not.toBeNull();
    mockLoads('full');
    fireEvent.click(within(section).getByRole('button', { name: 'נסו שוב' }));
    await waitFor(() => expect(section.querySelector('[data-history-stale]')).toBeNull());
  });

  it.each([
    ['the messages', ['interactions'], [], 'MC-2'],
    ['the plan and progress', ['plan', 'progress'], [], 'MC-13'],
    ['the link check', ['submissions'], [], 'MC-13'],
    ['the plan, with a started occurrence', ['plan'], [group('a1', 1)], 'MC-13'],
  ])('states a failed read of %s with a retry', async (_, failed, occurrences, expected) => {
    mockLoads(
      'full',
      history({
        occurrences,
        sources: failed.map((source) => ({ source, status: 'unavailable' })),
      }),
    );
    renderDetail();
    const section = await historySection();
    await waitFor(() =>
      expect(section.querySelector(`[data-message-class="${expected}"]`)).not.toBeNull(),
    );
    expect(section.textContent).not.toContain('לא נמצאו למשתתף זה פעילויות');
    fireEvent.click(within(section).getByRole('button', { name: 'נסו שוב' }));
    await waitFor(() => expect(vi.mocked(api.readParticipantHistory)).toHaveBeenCalledTimes(2));
  });

  it('offers a retry only for a conversation withheld because a read failed', async () => {
    const withheld = { verification: 'not_verifiable', message_class: 'MC-4', message_count: null };
    mockLoads(
      'full',
      history({
        occurrences: [
          group('a1', 1, { ...withheld, reason: 'link_check_unavailable' }),
          group('a2', 2, { ...withheld, reason: 'ambiguous_confirmations' }),
        ],
      }),
    );
    renderDetail();
    const section = await historySection();
    await waitFor(() => expect(section.querySelector('[data-activity-id="a2"]')).not.toBeNull());
    const retries = (id: string) =>
      within(section.querySelector(`[data-activity-id="${id}"]`) as HTMLElement).queryAllByRole(
        'button',
        { name: 'נסו שוב' },
      );
    expect(retries('a1')).toHaveLength(1);
    expect(retries('a2')).toHaveLength(0);
  });

  it('states that a participant without activities has none, with no claim about chat', async () => {
    mockLoads('full', history({ occurrences: [] }));
    renderDetail();
    expect(await screen.findByText(/לא נמצאו למשתתף זה פעילויות/)).toBeTruthy();
  });

  it('lists an unmatched message apart as metadata only', async () => {
    mockLoads(
      'full',
      history({
        unmatched_messages: [
          { sequence: 9, sender: 'assistant', created_at: '2027-01-05T10:31:00Z' },
        ],
      }),
    );
    renderDetail();
    const panel = await screen.findByRole('region', { name: 'הודעות שלא הותאמו להיסטוריה' });
    expect(panel.querySelectorAll('[data-unmatched-message]')).toHaveLength(1);
    expect(panel.querySelector('[data-plain-text]')).toBeNull();
    expect(panel.querySelector('[data-message-class="MC-24"]')).not.toBeNull();
  });
});
