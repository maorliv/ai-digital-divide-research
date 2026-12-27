// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api/participantsApi.ts';
import type { ParticipantState } from '../api/participantsApi.ts';
import { assignButtonLabel, dialogTitleAssign } from '../messages.he.ts';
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

function renderRoster() {
  function Host() {
    const [filteredOut, setFilteredOut] = useState(false);
    hooks.setFilteredOut = setFilteredOut;
    return (
      <ParticipantRoster
        experimentId="e1"
        participants={filteredOut ? [] : roster}
        allParticipants={roster}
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
});
