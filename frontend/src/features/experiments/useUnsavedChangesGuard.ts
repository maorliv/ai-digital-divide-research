import { createContext, useContext, useEffect, useId, useState } from 'react';

export interface UnsavedChangesRegistry {
  /** Reports whether the form with this id currently has unsaved changes. */
  register: (id: string, dirty: boolean) => void;
}

export const UnsavedChangesContext = createContext<UnsavedChangesRegistry | null>(null);

/**
 * Reports a form's dirty state to the surrounding provider. `dirty` must be false after a
 * successful save and when the text is back at the saved value. Without a provider it does nothing.
 */
export function useUnsavedChangesGuard(dirty: boolean): void {
  const registry = useContext(UnsavedChangesContext);
  const id = useId();
  useEffect(() => {
    registry?.register(id, dirty);
  }, [registry, id, dirty]);
  useEffect(
    () => () => {
      registry?.register(id, false);
    },
    [registry, id],
  );
}

/**
 * Compares a form's current values (as a signature string) with the last saved ones and reports
 * the result to the guard. Typing back the saved text makes the form clean again. After a save
 * of an existing entity, call `markSaved` with the signature of the values that were sent.
 */
export function useSavedBaseline(signature: string): { markSaved: (saved: string) => void } {
  const [saved, setSaved] = useState(signature);
  useUnsavedChangesGuard(signature !== saved);
  return { markSaved: setSaved };
}
