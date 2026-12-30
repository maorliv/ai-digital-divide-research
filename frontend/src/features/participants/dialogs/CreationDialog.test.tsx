// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../shared/api/index.ts';
import * as api from '../api/participantsApi.ts';
import type {
  AssignmentPreview,
  CreationResult,
  ParticipantState,
} from '../api/participantsApi.ts';
import {
  assignCreatedLabel,
  closeLabel,
  copyCodeLabel,
  createAnotherLabel,
  createSubmitLabel,
  creationAlreadyExistedText,
  creationCreatedNowText,
  creationConflictText,
  freezeWarningCancelLabel,
  freezeWarningConfirmLabel,
  freezeWarningTitle,
  retryCreationLabel,
} from '../messages.he.ts';
import { CreationDialog } from './CreationDialog.tsx';
import { useCreationSubmission } from './useCreationSubmission.ts';

vi.mock('../api/participantsApi.ts');

const NOW = '2026-01-01T00:00:00Z';

function preview(frozen = false): AssignmentPreview {
  return {
    experiment_id: 'e1',
    frozen,
    confirmation: 'c1',
    paths: [{ path_id: 'p1', path_name: 'מסלול ראשון', assignable: true, issues: [] }],
  };
}

function made(overrides: Partial<CreationResult> = {}): CreationResult {
  return {
    creation: 'created',
    replayed: false,
    participant_id: 'x',
    code: '482913',
    assignment: { outcome: 'none' },
    observed_state: null,
    ...overrides,
  };
}

function person(path: string | null = null): ParticipantState {
  return {
    participant_id: 'x',
    code: '482913',
    status: path ? 'assigned' : 'unassigned',
    assigned_path_id: path,
    created_at: NOW,
    assigned_at: null,
  };
}

const timeout = () => new ApiError({ kind: 'network' });
const http = (status: number, code?: string) =>
  new ApiError({ kind: 'http', status, detail: code ? { code } : undefined });

const names = new Map([['p1', 'מסלול ראשון']]);

/** The host keeps the pending submission above the dialog, as the tab does, and can close it. */
function Host({ roster }: { roster: ParticipantState[] }) {
  const submission = useCreationSubmission('e1');
  const [open, setOpen] = useState(true);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        פתיחה
      </button>
      {open ? (
        <CreationDialog
          experimentId="e1"
          participants={roster}
          pathNames={names}
          submission={submission}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </>
  );
}

function renderHost(roster: ParticipantState[] = []) {
  const router = createMemoryRouter([
    { path: '/', loader: () => ({}), Component: () => <Host roster={roster} /> },
  ]);
  return render(<RouterProvider router={router} />);
}

const press = async (name: string) => fireEvent.click(await screen.findByRole('button', { name }));
const reopen = () => press('פתיחה');
const choose = async () =>
  fireEvent.click(await screen.findByRole('radio', { name: 'מסלול ראשון' }));

let randomUuid: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  vi.mocked(api.readAssignmentPreview).mockResolvedValue(preview());
  let counter = 0;
  randomUuid = vi
    .spyOn(crypto, 'randomUUID')
    .mockImplementation(() => `00000000-0000-4000-8000-00000000000${++counter}`);
});

afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.restoreAllMocks();
  vi.resetAllMocks();
});

describe('request identifier lifecycle (P22)', () => {
  it('allocates nothing before the first send and one identifier for the submission', async () => {
    vi.mocked(api.createParticipant).mockResolvedValue(made());
    renderHost();
    await screen.findByText('לא נבחר מסלול. המשתתף ייווצר ללא מסלול.');
    expect(randomUuid).not.toHaveBeenCalled();
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
    expect(randomUuid).toHaveBeenCalledTimes(1);
    expect(vi.mocked(api.createParticipant).mock.calls[0]![1]).toMatchObject({
      request_id: '00000000-0000-4000-8000-000000000001',
      path_id: null,
    });
  });

  it('retries with the same identifier and path after a timeout, a close and a reopen', async () => {
    vi.mocked(api.createParticipant)
      .mockRejectedValueOnce(timeout())
      .mockResolvedValueOnce(made({ assignment: { outcome: 'assigned' } }));
    renderHost();
    await choose();
    await press(createSubmitLabel);
    await press(freezeWarningConfirmLabel);
    await screen.findByRole('button', { name: retryCreationLabel });
    // Close and reopen. The identifier and path stay, and nothing is allocated.
    await press(closeLabel);
    await reopen();
    expect(randomUuid).toHaveBeenCalledTimes(1);
    expect(api.createParticipant).toHaveBeenCalledTimes(1);
    // Only the retry action is offered. The path choice and creation are gone.
    expect(screen.queryByRole('radio')).toBeNull();
    expect(screen.queryByRole('button', { name: createSubmitLabel })).toBeNull();
    expect(screen.queryByRole('button', { name: createAnotherLabel })).toBeNull();
    await press(retryCreationLabel);
    await screen.findByText(creationCreatedNowText);
    const [first, second] = vi.mocked(api.createParticipant).mock.calls;
    expect(second![1]).toMatchObject({ request_id: first![1].request_id, path_id: 'p1' });
    // The retry carries no confirmation.
    expect(second![1].confirmation).toBeUndefined();
    expect(randomUuid).toHaveBeenCalledTimes(1);
  });

  it.each([
    ['a 5xx answer', http(500)],
    ['CREATION_NOT_CONFIRMED', http(503, 'CREATION_NOT_CONFIRMED')],
  ])('treats %s as unknown and shows no code', async (_label, failure) => {
    vi.mocked(api.createParticipant).mockRejectedValueOnce(failure);
    renderHost();
    await press(createSubmitLabel);
    await screen.findByRole('button', { name: retryCreationLabel });
    expect(screen.queryByText('482913')).toBeNull();
  });

  it('uses a fresh identifier after a definite rejection and after a confirmed creation', async () => {
    vi.mocked(api.createParticipant)
      .mockRejectedValueOnce(http(422))
      .mockResolvedValueOnce(made())
      .mockResolvedValueOnce(made());
    renderHost();
    await press(createSubmitLabel);
    await waitFor(() => expect(randomUuid).toHaveBeenCalledTimes(1));
    await screen.findByRole('button', { name: createSubmitLabel });
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
    expect(randomUuid).toHaveBeenCalledTimes(2);
    await press(createAnotherLabel);
    await press(createSubmitLabel);
    await waitFor(() => expect(api.createParticipant).toHaveBeenCalledTimes(3));
    expect(randomUuid).toHaveBeenCalledTimes(3);
    const ids = vi.mocked(api.createParticipant).mock.calls.map((call) => call[1].request_id);
    expect(new Set(ids).size).toBe(3);
  });
});

describe('freeze warning', () => {
  it('comes first for a path on a not frozen experiment, and cancelling sends nothing', async () => {
    renderHost();
    await choose();
    await press(createSubmitLabel);
    expect(await screen.findByText(freezeWarningTitle)).toBeTruthy();
    await press(freezeWarningCancelLabel);
    expect(api.createParticipant).not.toHaveBeenCalled();
    expect(randomUuid).not.toHaveBeenCalled();
  });

  it('sends the confirmation of the preview with the first send', async () => {
    vi.mocked(api.createParticipant).mockResolvedValue(made());
    renderHost();
    await choose();
    await press(createSubmitLabel);
    await press(freezeWarningConfirmLabel);
    await screen.findByText(creationCreatedNowText);
    expect(vi.mocked(api.createParticipant).mock.calls[0]![1]).toEqual({
      request_id: '00000000-0000-4000-8000-000000000001',
      path_id: 'p1',
      confirmation: 'c1',
    });
  });

  it('shows no warning when the experiment is already frozen', async () => {
    vi.mocked(api.readAssignmentPreview).mockResolvedValue(preview(true));
    vi.mocked(api.createParticipant).mockResolvedValue(made());
    renderHost();
    await choose();
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
    expect(screen.queryByText(freezeWarningTitle)).toBeNull();
  });
});

describe('outcomes', () => {
  it('describes a 201 and a 200 replay differently, and a replay has no assignment outcome', async () => {
    vi.mocked(api.createParticipant).mockResolvedValueOnce(
      made({
        replayed: true,
        creation: 'replayed',
        assignment: null,
        observed_state: person('p1'),
      }),
    );
    renderHost();
    await press(createSubmitLabel);
    expect(await screen.findByText(creationAlreadyExistedText)).toBeTruthy();
    expect(screen.queryByText(creationCreatedNowText)).toBeNull();
    expect(screen.getByText('482913')).toBeTruthy();
    expect(screen.queryByText(/השיוך/)).toBeNull();
  });

  it('shows a refused assignment with the participant, the code, the reason and the assign action', async () => {
    vi.mocked(api.createParticipant).mockResolvedValueOnce(
      made({
        assignment: { outcome: 'refused', code: 'PATH_NOT_ASSIGNABLE' },
        observed_state: person(null),
      }),
    );
    renderHost([person(null)]);
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
    expect(screen.getByText('482913')).toBeTruthy();
    expect(screen.getByText(/המשתתף נוצר, אבל השיוך לא בוצע/)).toBeTruthy();
    expect(screen.getByText('המצב שנקרא כעת: המשתתף ללא מסלול.')).toBeTruthy();
    expect(screen.getByRole('button', { name: assignCreatedLabel })).toBeTruthy();
    // There is no creation retry for a confirmed creation.
    expect(screen.queryByRole('button', { name: retryCreationLabel })).toBeNull();
  });

  it('recovers a refused assignment with the original expected state, not the refreshed one', async () => {
    vi.mocked(api.readAssignmentPreview).mockResolvedValue({
      ...preview(true),
      paths: [
        { path_id: 'p1', path_name: 'מסלול ראשון', assignable: true, issues: [] },
        { path_id: 'p2', path_name: 'מסלול שני', assignable: true, issues: [] },
      ],
    });
    vi.mocked(api.createParticipant).mockResolvedValueOnce(
      made({
        assignment: { outcome: 'refused', code: 'EXPERIMENT_BUSY' },
        observed_state: person(null),
      }),
    );
    vi.mocked(api.assignPath).mockRejectedValue(http(409, 'ASSIGNMENT_CHANGED'));
    // Another researcher assigned p2 before the roster was refreshed.
    renderHost([person('p2')]);
    await press(createSubmitLabel);
    await press(assignCreatedLabel);
    await choose();
    await press('שיוך');
    await waitFor(() => {
      expect(api.assignPath).toHaveBeenCalledWith(
        'x',
        expect.objectContaining({ path_id: 'p1', expected_path_id: null }),
      );
    });
  });

  it('shows an unknown assignment with the participant and code, never as a creation retry', async () => {
    vi.mocked(api.createParticipant).mockResolvedValueOnce(
      made({ assignment: { outcome: 'unknown' }, observed_state: person('p1') }),
    );
    renderHost([person('p1')]);
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
    expect(screen.getByText('482913')).toBeTruthy();
    expect(screen.getByText(/לא ניתן לדעת אם השיוך נשמר/)).toBeTruthy();
    expect(screen.getByText('המצב שנקרא כעת: המשתתף משויך למסלול מסלול ראשון.')).toBeTruthy();
    expect(screen.queryByRole('button', { name: retryCreationLabel })).toBeNull();
  });

  it('shows a conflict for REQUEST_ID_MISMATCH and sends, allocates and creates nothing more', async () => {
    vi.mocked(api.createParticipant).mockRejectedValueOnce(http(409, 'REQUEST_ID_MISMATCH'));
    renderHost();
    await press(createSubmitLabel);
    expect(await screen.findByText(creationConflictText)).toBeTruthy();
    expect(screen.queryByRole('button', { name: retryCreationLabel })).toBeNull();
    expect(api.createParticipant).toHaveBeenCalledTimes(1);
    expect(randomUuid).toHaveBeenCalledTimes(1);
  });
});

describe('create another (DD-15)', () => {
  it('makes a second participant with a new request, no remembered path and focus on the title', async () => {
    vi.mocked(api.createParticipant)
      .mockResolvedValueOnce(made({ code: '111111', participant_id: 'a' }))
      .mockResolvedValueOnce(made({ code: '222222', participant_id: 'b' }));
    renderHost();
    await choose();
    await press(createSubmitLabel);
    await press(freezeWarningConfirmLabel);
    await screen.findByText(creationCreatedNowText);
    expect(screen.getByRole('button', { name: `${copyCodeLabel} 111111` })).toBeTruthy();
    await press(createAnotherLabel);
    await screen.findByText('לא נבחר מסלול. המשתתף ייווצר ללא מסלול.');
    const radios = await screen.findAllByRole('radio');
    expect(radios.every((radio) => !(radio as HTMLInputElement).checked)).toBe(true);
    await waitFor(() => expect(document.activeElement?.id).toBe('creation-dialog-title'));
    expect(sessionStorage.length).toBe(0);
    await press(createSubmitLabel);
    await screen.findByText(creationCreatedNowText);
    expect(screen.getByRole('button', { name: `${copyCodeLabel} 222222` })).toBeTruthy();
    const [first, second] = vi.mocked(api.createParticipant).mock.calls;
    expect(second![1].request_id).not.toBe(first![1].request_id);
    expect(second![1].path_id).toBeNull();
    expect(second![1].confirmation).toBeUndefined();
  });

  it('is offered after a definite rejection and never while the outcome is unknown', async () => {
    vi.mocked(api.createParticipant)
      .mockRejectedValueOnce(http(422))
      .mockRejectedValueOnce(timeout());
    renderHost();
    expect(screen.queryByRole('button', { name: createAnotherLabel })).toBeNull();
    await press(createSubmitLabel);
    await press(createAnotherLabel);
    await press(createSubmitLabel);
    await screen.findByRole('button', { name: retryCreationLabel });
    expect(screen.queryByRole('button', { name: createAnotherLabel })).toBeNull();
  });
});
