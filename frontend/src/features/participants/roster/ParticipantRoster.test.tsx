// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../shared/api/index.ts';
import * as api from '../api/participantsApi.ts';
import type { ParticipantState } from '../api/participantsApi.ts';
import { participantCodeMessages } from '../errorMessages.ts';
import { assignButtonLabel, dialogTitleAssign, reassignButtonLabel } from '../messages.he.ts';
import { ParticipantRoster } from './ParticipantRoster.tsx';

vi.mock('../api/participantsApi.ts');

const roster: ParticipantState[] = [
  {
    participant_id: 'x',
    code: '123456',
    status: 'unassigned',
    assigned_path_id: null,
    created_at: '2026-01-01T00:00:00Z',
    assigned_at: null,
  },
];

const hooks: { setFilteredOut: (value: boolean) => void } = { setFilteredOut: () => {} };

function renderRoster(rows: ParticipantState[] = roster) {
  function Host() {
    const [filteredOut, setFilteredOut] = useState(false);
    hooks.setFilteredOut = setFilteredOut;
    return (
      <ParticipantRoster
        experimentId="e1"
        participants={filteredOut ? [] : rows}
        allParticipants={rows}
        pathNames={new Map()}
        hasParticipants
      />
    );
  }
  const router = createMemoryRouter([{ path: '/', loader: () => ({}), Component: Host }]);
  return render(<RouterProvider router={router} />);
}

beforeEach(() => {
  vi.mocked(api.readAssignmentPreview).mockResolvedValue({
    experiment_id: 'e1',
    frozen: false,
    confirmation: 'c1',
    paths: [],
  });
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe('participant roster', () => {
  it('keeps the open assignment dialog when the filter hides every row', async () => {
    renderRoster();
    fireEvent.click(await screen.findByRole('button', { name: assignButtonLabel }));
    expect(await screen.findByText(new RegExp(dialogTitleAssign))).toBeTruthy();
    act(() => hooks.setFilteredOut(true));
    expect(screen.getByText(/אין משתתפים שמתאימים לסינון/)).toBeTruthy();
    expect(screen.getByText(new RegExp(dialogTitleAssign))).toBeTruthy();
  });

  it('keeps the error and the original expected state after ASSIGNMENT_NOT_CONFIRMED with every row filtered out', async () => {
    vi.mocked(api.readAssignmentPreview).mockResolvedValue({
      experiment_id: 'e1',
      frozen: true,
      confirmation: 'c1',
      paths: [
        { path_id: 'p1', path_name: 'first path', assignable: true, issues: [] },
        { path_id: 'p3', path_name: 'third path', assignable: true, issues: [] },
      ],
    });
    vi.mocked(api.assignPath)
      .mockRejectedValueOnce(
        new ApiError({ kind: 'http', status: 503, detail: { code: 'ASSIGNMENT_NOT_CONFIRMED' } }),
      )
      .mockResolvedValue({} as api.AssignmentWrite);
    const assigned: ParticipantState[] = [
      { ...roster[0]!, status: 'assigned', assigned_path_id: 'p3' },
    ];
    renderRoster(assigned);
    fireEvent.click(await screen.findByRole('button', { name: reassignButtonLabel }));
    fireEvent.click(await screen.findByRole('radio', { name: 'first path' }));
    fireEvent.click(screen.getByRole('button', { name: assignButtonLabel }));
    expect(await screen.findByText(participantCodeMessages.ASSIGNMENT_NOT_CONFIRMED!)).toBeTruthy();
    act(() => hooks.setFilteredOut(true));
    expect(screen.getByText(participantCodeMessages.ASSIGNMENT_NOT_CONFIRMED!)).toBeTruthy();
    fireEvent.click(await screen.findByRole('radio', { name: 'first path' }));
    fireEvent.click(screen.getByRole('button', { name: assignButtonLabel }));
    await waitFor(() => expect(api.assignPath).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.assignPath).mock.calls[1]![1].expected_path_id).toBe('p3');
  });
});
