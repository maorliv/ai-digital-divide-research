import { useState } from 'react';
import { useRevalidator } from 'react-router';
import { getErrorMessage } from '../../shared/api/index.ts';
import { revealsChangedState } from './errorMessages.ts';

export interface ParticipantAction {
  pending: boolean;
  /** Central Hebrew message of the last failure, else null. */
  message: string | null;
  /** Runs a write. Returns true on success. A failure keeps the caller's entered data. */
  run: (action: () => Promise<unknown>) => Promise<boolean>;
}

/**
 * Runs a participants write and revalidates the router, which reloads the shell header and
 * the overview without a page reload. A failure that reveals changed state also revalidates.
 */
export function useParticipantAction(): ParticipantAction {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const revalidator = useRevalidator();

  async function run(action: () => Promise<unknown>): Promise<boolean> {
    setPending(true);
    setError(null);
    try {
      await action();
      await revalidator.revalidate();
      return true;
    } catch (caught) {
      setError(caught);
      if (revealsChangedState(caught)) {
        await revalidator.revalidate();
      }
      return false;
    } finally {
      setPending(false);
    }
  }

  return { pending, message: error === null ? null : getErrorMessage(error), run };
}
