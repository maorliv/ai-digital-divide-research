// @vitest-environment jsdom
import { act, render } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { describe, expect, it, vi } from 'vitest';
import { ApiError, getErrorMessage } from '../../shared/api/index.ts';
import { participantCodeMessages } from './errorMessages.ts';
import { useParticipantAction, type ParticipantAction } from './useParticipantAction.ts';

// The closed set of codes in backend/app/modules/participants/errors.py.
const closedSetCodes = [
  'PARTICIPANT_NOT_FOUND',
  'ASSIGNMENT_LOCKED',
  'ASSIGNMENT_CHANGED',
  'ASSIGNMENT_NOT_SAVED',
  'ASSIGNMENT_NOT_CONFIRMED',
  'REQUEST_ID_MISMATCH',
  'CREATION_NOT_SAVED',
  'CREATION_NOT_CONFIRMED',
  'PATH_NOT_ASSIGNABLE',
  'PATH_NOT_IN_EXPERIMENT',
  'CONFIRMATION_REQUIRED',
  'CONFIRMATION_STALE',
];

function setup() {
  const loader = vi.fn(() => ({}));
  const captured: { current: ParticipantAction | null } = { current: null };
  function Probe() {
    captured.current = useParticipantAction();
    return null;
  }
  const router = createMemoryRouter([{ path: '/', loader, Component: Probe }]);
  render(<RouterProvider router={router} />);
  return { loader, captured };
}

describe('participants error messages', () => {
  it('has its own Hebrew message for every code of the closed set', () => {
    expect(Object.keys(participantCodeMessages).sort()).toEqual([...closedSetCodes].sort());
    for (const code of closedSetCodes) {
      const message = getErrorMessage(
        new ApiError({ kind: 'http', status: 409, detail: { code } }),
      );
      expect(message).toBe(participantCodeMessages[code]);
      expect(message).toMatch(/[\u0590-\u05FF]/);
    }
  });
});

describe('useParticipantAction', () => {
  it('revalidates the loaders after a successful write', async () => {
    const { loader, captured } = setup();
    await vi.waitFor(() => expect(captured.current).not.toBeNull());
    let ok = false;
    await act(async () => {
      ok = await captured.current!.run(() => Promise.resolve({ outcome: 'assigned' }));
    });
    expect(ok).toBe(true);
    expect(loader).toHaveBeenCalledTimes(2);
  });

  it('refreshes the displayed state after ASSIGNMENT_LOCKED and shows the Hebrew message', async () => {
    const { loader, captured } = setup();
    await vi.waitFor(() => expect(captured.current).not.toBeNull());
    await act(async () => {
      await captured.current!.run(() =>
        Promise.reject(
          new ApiError({ kind: 'http', status: 409, detail: { code: 'ASSIGNMENT_LOCKED' } }),
        ),
      );
    });
    expect(loader).toHaveBeenCalledTimes(2);
    expect(captured.current!.message).toBe(participantCodeMessages.ASSIGNMENT_LOCKED);
  });

  it('does not revalidate after a failure that reveals no changed state', async () => {
    const { loader, captured } = setup();
    await vi.waitFor(() => expect(captured.current).not.toBeNull());
    await act(async () => {
      await captured.current!.run(() => Promise.reject(new ApiError({ kind: 'network' })));
    });
    expect(loader).toHaveBeenCalledTimes(1);
    expect(captured.current!.message).toMatch(/[\u0590-\u05FF]/);
  });
});
