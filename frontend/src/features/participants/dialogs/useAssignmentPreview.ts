import { useCallback, useEffect, useState } from 'react';
import { ApiError, getErrorMessage } from '../../../shared/api/index.ts';
import { readAssignmentPreview, type AssignmentPreview } from '../api/participantsApi.ts';

export type PreviewState =
  | { status: 'loading' }
  | { status: 'ready'; preview: AssignmentPreview }
  /** The preview could not be established. No older data is kept (P24). */
  | { status: 'busy' }
  | { status: 'failed'; message: string };

/**
 * Fetches the assignment preview when it mounts and again on `reload`. Every fetch first drops the
 * previous preview, so a warning, an issue or a confirmation from older data is never shown.
 */
export function useAssignmentPreview(experimentId: string): {
  state: PreviewState;
  reload: () => void;
} {
  const [state, setState] = useState<PreviewState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    readAssignmentPreview(experimentId, controller.signal).then(
      (preview) => setState({ status: 'ready', preview }),
      (error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.code === 'EXPERIMENT_BUSY') {
          setState({ status: 'busy' });
        } else {
          setState({ status: 'failed', message: getErrorMessage(error) });
        }
      },
    );
    return () => controller.abort();
  }, [experimentId, attempt]);

  const reload = useCallback(() => {
    setState({ status: 'loading' });
    setAttempt((value) => value + 1);
  }, []);

  return { state, reload };
}
