// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../shared/api/index.ts';
import { reasonMessages } from '../../../shared/messages/reasonMessages.he.ts';
import * as api from '../api/participantsApi.ts';
import type { AssignmentPreview, ParticipantState } from '../api/participantsApi.ts';
import { participantCodeMessages } from '../errorMessages.ts';
import {
  busyPreviewMessage,
  cancelLabel,
  continueLabel,
  freezeWarningCancelLabel,
  freezeWarningConfirmLabel,
  freezeWarningTitle,
  unassignButtonLabel,
  unassignConfirmLabel,
} from '../messages.he.ts';
import { AssignmentDialog } from './AssignmentDialog.tsx';

vi.mock('../api/participantsApi.ts');

const NOW = '2026-01-01T00:00:00Z';

function preview(overrides: Partial<AssignmentPreview> = {}): AssignmentPreview {
  return {
    experiment_id: 'e1',
    frozen: false,
    confirmation: 'c1',
    paths: [
      { path_id: 'p1', path_name: 'מסלול ראשון', assignable: true, issues: [] },
      {
        path_id: 'p2',
        path_name: 'מסלול חסר',
        assignable: false,
        issues: [{ code: 'PATH_HAS_NO_ACTIVITIES' }],
      },
      { path_id: 'p3', path_name: 'מסלול שלישי', assignable: true, issues: [] },
    ],
    ...overrides,
  };
}

function person(path: string | null): ParticipantState {
  return {
    participant_id: 'x',
    code: '123456',
    status: path ? 'assigned' : 'unassigned',
    assigned_path_id: path,
    created_at: NOW,
    assigned_at: null,
  };
}

function rejection(code: string, status = 409) {
  return new ApiError({ kind: 'http', status, detail: { code } });
}

const hooks: { setRoster: (roster: ParticipantState[]) => void } = { setRoster: () => {} };
const onClose = vi.fn();

function renderDialog(initial: ParticipantState) {
  function Host() {
    const [roster, setRoster] = useState([initial]);
    hooks.setRoster = setRoster;
    return (
      <AssignmentDialog
        experimentId="e1"
        participantId="x"
        participants={roster}
        onClose={onClose}
      />
    );
  }
  const router = createMemoryRouter([{ path: '/', loader: () => ({}), Component: Host }]);
  return render(<RouterProvider router={router} />);
}

async function choose(name: string) {
  fireEvent.click(await screen.findByRole('radio', { name }));
}

const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

beforeEach(() => {
  vi.mocked(api.readAssignmentPreview).mockResolvedValue(preview());
  vi.mocked(api.assignPath).mockResolvedValue({} as api.AssignmentWrite);
  vi.mocked(api.unassignPath).mockResolvedValue({} as api.AssignmentWrite);
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe('freeze warning', () => {
  it('is built from the preview, lists every blocked path with its reason, and cancel sends nothing', async () => {
    renderDialog(person(null));
    await choose('מסלול ראשון');
    press(continueLabel);
    expect(await screen.findByText(freezeWarningTitle)).toBeTruthy();
    expect(screen.getByText('מסלול חסר')).toBeTruthy();
    expect(screen.getByText(reasonMessages.PATH_HAS_NO_ACTIVITIES!)).toBeTruthy();
    press(freezeWarningCancelLabel);
    expect(onClose).toHaveBeenCalled();
    expect(api.assignPath).not.toHaveBeenCalled();
  });

  it('shows the warning even when every path is assignable', async () => {
    vi.mocked(api.readAssignmentPreview).mockResolvedValue(
      preview({
        paths: [{ path_id: 'p1', path_name: 'מסלול ראשון', assignable: true, issues: [] }],
      }),
    );
    renderDialog(person(null));
    await choose('מסלול ראשון');
    press(continueLabel);
    expect(await screen.findByText(freezeWarningTitle)).toBeTruthy();
  });

  it('sends the confirmation of the preview and an explicit null expected_path_id', async () => {
    renderDialog(person(null));
    await choose('מסלול ראשון');
    press(continueLabel);
    press(freezeWarningConfirmLabel);
    await waitFor(() => expect(api.assignPath).toHaveBeenCalledTimes(1));
    const body = vi.mocked(api.assignPath).mock.calls[0]![1];
    expect(body).toEqual({ path_id: 'p1', expected_path_id: null, confirmation: 'c1' });
    expect(body).toHaveProperty('expected_path_id', null);
    await waitFor(() => expect(onClose).toHaveBeenCalled());
  });

  it('shows no warning and sends no confirmation for a frozen experiment', async () => {
    vi.mocked(api.readAssignmentPreview).mockResolvedValue(preview({ frozen: true }));
    renderDialog(person('p3'));
    await choose('מסלול ראשון');
    press('שיוך');
    await waitFor(() => expect(api.assignPath).toHaveBeenCalledTimes(1));
    expect(screen.queryByText(freezeWarningTitle)).toBeNull();
    const body = vi.mocked(api.assignPath).mock.calls[0]![1];
    expect(body.expected_path_id).toBe('p3');
    expect(body.confirmation).toBeUndefined();
  });
});

describe('rejections', () => {
  it('refetches the preview after a stale confirmation and needs a new confirmation', async () => {
    vi.mocked(api.readAssignmentPreview)
      .mockResolvedValueOnce(preview())
      .mockResolvedValueOnce(preview({ confirmation: 'c2' }));
    vi.mocked(api.assignPath).mockRejectedValueOnce(rejection('CONFIRMATION_STALE'));
    renderDialog(person(null));
    await choose('מסלול ראשון');
    press(continueLabel);
    press(freezeWarningConfirmLabel);
    await waitFor(() => expect(api.readAssignmentPreview).toHaveBeenCalledTimes(2));
    expect(api.assignPath).toHaveBeenCalledTimes(1);
    expect(await screen.findByText(freezeWarningTitle)).toBeTruthy();
    expect(screen.getByText(participantCodeMessages.CONFIRMATION_STALE!)).toBeTruthy();
    press(freezeWarningConfirmLabel);
    await waitFor(() => expect(api.assignPath).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.assignPath).mock.calls[1]![1].confirmation).toBe('c2');
  });

  it('refetches after a not assignable rejection and clears the selection', async () => {
    vi.mocked(api.readAssignmentPreview)
      .mockResolvedValueOnce(preview())
      .mockResolvedValueOnce(
        preview({
          paths: [
            {
              path_id: 'p1',
              path_name: 'מסלול ראשון',
              assignable: false,
              issues: [{ code: 'REFERENCE_INVALID' }],
            },
            { path_id: 'p3', path_name: 'מסלול שלישי', assignable: true, issues: [] },
          ],
        }),
      );
    vi.mocked(api.assignPath).mockRejectedValueOnce(rejection('PATH_NOT_ASSIGNABLE'));
    renderDialog(person(null));
    await choose('מסלול ראשון');
    press(continueLabel);
    press(freezeWarningConfirmLabel);
    expect(await screen.findByText(reasonMessages.REFERENCE_INVALID!)).toBeTruthy();
    expect(screen.getByText(participantCodeMessages.PATH_NOT_ASSIGNABLE!)).toBeTruthy();
    expect(
      (screen.getByRole('button', { name: continueLabel }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it('describes an unknown outcome as such and retries with the original expected state', async () => {
    vi.mocked(api.assignPath).mockRejectedValueOnce(rejection('ASSIGNMENT_NOT_CONFIRMED', 503));
    vi.mocked(api.readAssignmentPreview).mockImplementation(() =>
      Promise.resolve(preview({ frozen: true })),
    );
    renderDialog(person('p3'));
    await choose('מסלול ראשון');
    press('שיוך');
    expect(await screen.findByText(participantCodeMessages.ASSIGNMENT_NOT_CONFIRMED!)).toBeTruthy();
    // The roster was refreshed and now shows another path. The retry must not follow it.
    act(() => hooks.setRoster([person('p1')]));
    await choose('מסלול ראשון');
    press('שיוך');
    await waitFor(() => expect(api.assignPath).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.assignPath).mock.calls[1]![1].expected_path_id).toBe('p3');
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
  });

  it('keeps the dialog open with the Hebrew message when the request fails', async () => {
    vi.mocked(api.assignPath).mockRejectedValueOnce(rejection('ASSIGNMENT_CHANGED'));
    renderDialog(person(null));
    await choose('מסלול ראשון');
    press(continueLabel);
    press(freezeWarningConfirmLabel);
    expect(await screen.findByText(participantCodeMessages.ASSIGNMENT_CHANGED!)).toBeTruthy();
    expect(onClose).not.toHaveBeenCalled();
  });

  it('adopts the observed path after ASSIGNMENT_CHANGED and retries with it as expected state', async () => {
    vi.mocked(api.assignPath).mockRejectedValueOnce(rejection('ASSIGNMENT_CHANGED'));
    renderDialog(person(null));
    await choose('מסלול ראשון');
    press(continueLabel);
    press(freezeWarningConfirmLabel);
    expect(await screen.findByText(participantCodeMessages.ASSIGNMENT_CHANGED!)).toBeTruthy();
    // The roster refresh shows that another writer assigned p3.
    act(() => hooks.setRoster([person('p3')]));
    expect(await screen.findByRole('button', { name: unassignButtonLabel })).toBeTruthy();
    expect(
      (screen.getByRole('button', { name: continueLabel }) as HTMLButtonElement).disabled,
    ).toBe(true);
    await choose('מסלול ראשון');
    press(continueLabel);
    press(freezeWarningConfirmLabel);
    await waitFor(() => expect(api.assignPath).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.assignPath).mock.calls[1]![1].expected_path_id).toBe('p3');
  });

  it('sends no assignment while the preview is busy', async () => {
    vi.mocked(api.readAssignmentPreview).mockRejectedValue(rejection('EXPERIMENT_BUSY'));
    renderDialog(person(null));
    expect(await screen.findByText(busyPreviewMessage)).toBeTruthy();
    expect(
      (screen.getByRole('button', { name: continueLabel }) as HTMLButtonElement).disabled,
    ).toBe(true);
    expect(api.assignPath).not.toHaveBeenCalled();
  });
});

describe('unassign', () => {
  it('is offered only for an assigned participant and sends the expected path', async () => {
    renderDialog(person('p3'));
    await screen.findAllByRole('radio');
    press(unassignButtonLabel);
    press(unassignConfirmLabel);
    await waitFor(() => expect(api.unassignPath).toHaveBeenCalledWith('x', 'p3'));
  });

  it('is not offered for an unassigned participant', async () => {
    renderDialog(person(null));
    await screen.findAllByRole('radio');
    expect(screen.queryByRole('button', { name: unassignButtonLabel })).toBeNull();
  });

  it('cancel returns to the choices without a request', async () => {
    renderDialog(person('p3'));
    await screen.findAllByRole('radio');
    press(unassignButtonLabel);
    press(cancelLabel);
    expect(await screen.findAllByRole('radio')).toHaveLength(3);
    expect(api.unassignPath).not.toHaveBeenCalled();
  });
});
