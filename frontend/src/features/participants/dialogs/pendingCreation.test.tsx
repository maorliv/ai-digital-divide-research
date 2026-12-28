// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../shared/api/index.ts';
import * as api from '../api/participantsApi.ts';
import type { AssignmentPreview, CreationResult } from '../api/participantsApi.ts';
import { participantCodeMessages } from '../errorMessages.ts';
import {
  assignCreatedLabel,
  closeLabel,
  createAnotherLabel,
  createSubmitLabel,
  creationAlreadyExistedText,
  creationConflictText,
  creationCreatedNowText,
  creationUnknownText,
  observedStateText,
  pendingDiscardedNotice,
  pendingRestoredNotice,
  retryCreationLabel,
  storageUnavailableNotice,
} from '../messages.he.ts';
import { CreationDialog } from './CreationDialog.tsx';
import { pendingCreationKey } from './pendingCreation.ts';
import { useCreationSubmission } from './useCreationSubmission.ts';

vi.mock('../api/participantsApi.ts');

const EXPERIMENT = 'e1';
const KEY = pendingCreationKey(EXPERIMENT);
const REQUEST_ID = '11111111-1111-4111-8111-111111111111';
const PATH_ID = '22222222-2222-4222-8222-222222222222';
const FRESH_ID = '33333333-3333-4333-8333-333333333333';

const preview: AssignmentPreview = {
  experiment_id: EXPERIMENT,
  frozen: true,
  confirmation: 'secret-confirmation',
  paths: [{ path_id: PATH_ID, path_name: 'path one', assignable: true, issues: [] }],
};

function made(overrides: Partial<CreationResult> = {}): CreationResult {
  return {
    creation: 'created',
    replayed: false,
    participant_id: 'participant-record-id',
    code: '482913',
    assignment: { outcome: 'none' },
    observed_state: null,
    ...overrides,
  };
}

const network = () => new ApiError({ kind: 'network' });
const http = (status: number, code?: string) =>
  new ApiError({ kind: 'http', status, detail: code ? { code } : undefined });
const names = new Map([[PATH_ID, 'path one']]);

function Host() {
  const submission = useCreationSubmission(EXPERIMENT, names);
  const [open, setOpen] = useState(true);
  return open ? (
    <CreationDialog
      experimentId={EXPERIMENT}
      participants={[]}
      pathNames={names}
      submission={submission}
      onClose={() => setOpen(false)}
    />
  ) : null;
}

function mount() {
  const router = createMemoryRouter([{ path: '/', loader: () => ({}), Component: Host }]);
  return render(<RouterProvider router={router} />);
}

const press = async (name: string) => fireEvent.click(await screen.findByRole('button', { name }));
const stored = () => JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as unknown;
const seed = (value: unknown) =>
  sessionStorage.setItem(KEY, typeof value === 'string' ? value : JSON.stringify(value));
const pending = { experiment_id: EXPERIMENT, request_id: REQUEST_ID, path_id: PATH_ID };

let randomUuid: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  sessionStorage.clear();
  vi.mocked(api.readAssignmentPreview).mockResolvedValue(preview);
  randomUuid = vi.spyOn(crypto, 'randomUUID').mockImplementation(() => FRESH_ID);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.resetAllMocks();
  sessionStorage.clear();
});

describe('pending creation metadata (P18, P22)', () => {
  it('writes exactly three keys before the first request, with a null path as null', async () => {
    const order: string[] = [];
    const original = Storage.prototype.setItem;
    const setItem = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(function (
      this: Storage,
      key: string,
      value: string,
    ) {
      order.push('write');
      original.call(this, key, value);
    });
    vi.mocked(api.createParticipant).mockImplementation(() => {
      order.push('request');
      return Promise.reject(network());
    });
    mount();
    await press(createSubmitLabel);
    await screen.findByRole('button', { name: retryCreationLabel });
    expect(order).toEqual(['write', 'request']);
    const [, written] = setItem.mock.calls[0]!;
    expect(Object.keys(JSON.parse(written) as object).sort()).toEqual([
      'experiment_id',
      'path_id',
      'request_id',
    ]);
    expect(JSON.parse(written)).toEqual({
      experiment_id: EXPERIMENT,
      request_id: FRESH_ID,
      path_id: null,
    });
  });

  it('opens a restored entry as unknown, sends nothing, and sends one request per retry', async () => {
    seed(pending);
    vi.mocked(api.createParticipant).mockRejectedValueOnce(network()).mockResolvedValueOnce(made());
    mount();
    await screen.findByText(pendingRestoredNotice);
    expect(api.createParticipant).not.toHaveBeenCalled();
    expect(randomUuid).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: createSubmitLabel })).toBeNull();
    await press(retryCreationLabel);
    await screen.findByRole('button', { name: retryCreationLabel });
    expect(api.createParticipant).toHaveBeenCalledTimes(1);
    // The failed retry keeps the entry, and the next activation is again exactly one request.
    expect(stored()).toEqual(pending);
    await press(retryCreationLabel);
    await screen.findByText(creationCreatedNowText);
    expect(api.createParticipant).toHaveBeenCalledTimes(2);
    for (const call of vi.mocked(api.createParticipant).mock.calls) {
      expect(call[1]).toEqual({
        request_id: REQUEST_ID,
        path_id: PATH_ID,
        confirmation: undefined,
      });
    }
    expect(randomUuid).not.toHaveBeenCalled();
  });

  it('shows a 201 retry as created now, clears the entry, and stores no code or record', async () => {
    seed(pending);
    vi.mocked(api.createParticipant).mockResolvedValue(made());
    mount();
    await press(retryCreationLabel);
    await screen.findByText(creationCreatedNowText);
    expect(stored()).toBeNull();
    expect(JSON.stringify({ ...sessionStorage })).not.toMatch(/482913|participant-record|secret/);
    expect(localStorage.length).toBe(0);
  });

  it('shows a 200 replay as already existing, without an assignment outcome, and clears', async () => {
    seed(pending);
    vi.mocked(api.createParticipant).mockResolvedValue(
      made({ creation: 'replayed', replayed: true, assignment: null }),
    );
    mount();
    await press(retryCreationLabel);
    await screen.findByText(creationAlreadyExistedText);
    expect(screen.queryByText(creationCreatedNowText)).toBeNull();
    expect(stored()).toBeNull();
  });

  it.each([
    ['unassigned with a requested path', 'unassigned', null, pending, true],
    [
      'unassigned without a requested path',
      'unassigned',
      null,
      { ...pending, path_id: null },
      false,
    ],
    ['already assigned', 'assigned', PATH_ID, pending, false],
  ] as const)(
    'after a 200 replay shows the observed state and offers assignment only when %s',
    async (_label, status, assignedPathId, entry, offered) => {
      seed(entry);
      vi.mocked(api.createParticipant).mockResolvedValue(
        made({
          creation: 'replayed',
          replayed: true,
          assignment: null,
          observed_state: {
            participant_id: 'participant-record-id',
            code: '482913',
            status,
            assigned_path_id: assignedPathId,
            created_at: '2026-12-28T00:00:00Z',
            assigned_at: assignedPathId === null ? null : '2026-12-28T00:00:00Z',
          },
        }),
      );
      mount();
      await press(retryCreationLabel);
      await screen.findByText(creationAlreadyExistedText);
      expect(
        screen.getByText(observedStateText(assignedPathId === null ? null : 'path one')),
      ).toBeTruthy();
      expect(screen.queryByRole('button', { name: assignCreatedLabel }) !== null).toBe(offered);
    },
  );

  it.each([
    ['confirmed', () => Promise.resolve(made()), creationCreatedNowText],
    ['rejected', () => Promise.reject(http(422)), createSubmitLabel],
    ['a conflict', () => Promise.reject(http(409, 'REQUEST_ID_MISMATCH')), creationConflictText],
  ])('clears the restored notice once the outcome is %s', async (_label, answer, shown) => {
    seed(pending);
    vi.mocked(api.createParticipant).mockImplementation(answer);
    mount();
    await screen.findByText(pendingRestoredNotice);
    await press(retryCreationLabel);
    await screen.findAllByText(shown);
    expect(screen.queryByText(pendingRestoredNotice)).toBeNull();
  });

  it('on CREATION_NOT_SAVED says only that nothing was created and keeps the same request', async () => {
    seed(pending);
    vi.mocked(api.createParticipant)
      .mockRejectedValueOnce(http(500, 'CREATION_NOT_SAVED'))
      .mockResolvedValueOnce(made());
    mount();
    await press(retryCreationLabel);
    await screen.findByText(participantCodeMessages.CREATION_NOT_SAVED!);
    expect(screen.queryByText(creationUnknownText)).toBeNull();
    expect(stored()).toEqual(pending);
    await press(retryCreationLabel);
    await screen.findByText(creationCreatedNowText);
    for (const call of vi.mocked(api.createParticipant).mock.calls) {
      expect(call[1]).toMatchObject({ request_id: REQUEST_ID, path_id: PATH_ID });
    }
    expect(randomUuid).not.toHaveBeenCalled();
  });

  it.each([
    ['404', http(404)],
    ['422', http(422)],
  ])('clears the entry after a definite %s rejection', async (_label, failure) => {
    seed(pending);
    vi.mocked(api.createParticipant).mockRejectedValue(failure);
    mount();
    await press(retryCreationLabel);
    await screen.findByRole('button', { name: createSubmitLabel });
    expect(stored()).toBeNull();
  });

  it.each([
    ['CREATION_NOT_CONFIRMED', http(503, 'CREATION_NOT_CONFIRMED')],
    ['a network error', network()],
    ['a 5xx answer', http(500)],
  ])('keeps the entry after %s', async (_label, failure) => {
    seed(pending);
    vi.mocked(api.createParticipant).mockRejectedValue(failure);
    mount();
    await press(retryCreationLabel);
    await screen.findByRole('button', { name: retryCreationLabel });
    expect(stored()).toEqual(pending);
  });

  it('clears the entry on REQUEST_ID_MISMATCH and sends nothing further', async () => {
    seed(pending);
    vi.mocked(api.createParticipant).mockRejectedValue(http(409, 'REQUEST_ID_MISMATCH'));
    mount();
    await press(retryCreationLabel);
    await screen.findByText(creationConflictText);
    expect(stored()).toBeNull();
    expect(api.createParticipant).toHaveBeenCalledTimes(1);
    expect(randomUuid).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: createAnotherLabel })).toBeNull();
  });

  it('keeps new creation unavailable until the restored request is reconciled', async () => {
    seed(pending);
    mount();
    await screen.findByText(pendingRestoredNotice);
    await press(closeLabel);
    expect(stored()).toEqual(pending);
  });

  it('works from page memory with a notice when storage throws on write', async () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('full', 'QuotaExceededError');
    });
    vi.mocked(api.createParticipant).mockResolvedValue(made());
    mount();
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
    expect(api.createParticipant).toHaveBeenCalledTimes(1);
  });

  it('shows the unavailable-storage notice while the submission is unresolved', async () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('full', 'QuotaExceededError');
    });
    vi.mocked(api.createParticipant).mockRejectedValue(network());
    mount();
    await press(createSubmitLabel);
    await screen.findByText(storageUnavailableNotice);
  });

  it('keeps working when storage throws on read and on remove', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    vi.mocked(api.createParticipant).mockResolvedValue(made());
    mount();
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
  });

  it.each([
    ['invalid JSON', '{not json'],
    ['extra fields', { ...pending, code: '482913' }],
    ['another experiment', { ...pending, experiment_id: 'other' }],
    ['a non-UUID request id', { ...pending, request_id: 'abc' }],
    ['a non-UUID path id', { ...pending, path_id: 'p1' }],
    ['an oversized value', 'x'.repeat(5000)],
  ])('removes %s with a notice and restores no dialog', async (_label, value) => {
    seed(value);
    mount();
    await screen.findByText(pendingDiscardedNotice);
    expect(sessionStorage.getItem(KEY)).toBeNull();
    expect(screen.queryByRole('button', { name: retryCreationLabel })).toBeNull();
    expect(api.createParticipant).not.toHaveBeenCalled();
  });
});

describe('static check on browser storage (P18)', () => {
  const files = import.meta.glob<string>('../**/*.{ts,tsx}', {
    query: '?raw',
    import: 'default',
    eager: true,
  });
  const production = Object.entries(files).filter(([path]) => !/\.test\.tsx?$/.test(path));

  it('only the pending-creation module touches browser storage, and it writes once', () => {
    const users = production
      .filter(([, source]) =>
        /sessionStorage|localStorage|indexedDB|document\.cookie|history\.(push|replace)State/.test(
          source,
        ),
      )
      .map(([path]) => path);
    expect(users).toEqual(['./pendingCreation.ts']);
    const source = files['./pendingCreation.ts']!;
    expect(source.match(/setItem\(/g)).toHaveLength(1);
  });
});
