import { useState } from 'react';

import { getExperimentErrorMessage, getFieldErrors, type FieldError } from './errorMessages.ts';

export interface SaveState {
  pending: boolean;
  /** Central Hebrew message of the last failed save when it has no field messages, else null. */
  message: string | null;
  fieldErrors: FieldError[];
  /** Runs a save. A failure only records the error: the form keeps the entered values. */
  run: (action: () => Promise<unknown>, onSaved?: () => void) => Promise<void>;
}

export function useSave(): SaveState {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run(action: () => Promise<unknown>, onSaved?: () => void) {
    setPending(true);
    setError(null);
    try {
      await action();
      onSaved?.();
    } catch (caught) {
      setError(caught);
    } finally {
      setPending(false);
    }
  }

  const fieldErrors = getFieldErrors(error);
  return {
    pending,
    // A 422 is shown next to its fields, so the general message is for all other failures.
    message: error === null || fieldErrors.length > 0 ? null : getExperimentErrorMessage(error),
    fieldErrors,
    run,
  };
}
