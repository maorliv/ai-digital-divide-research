import { useCallback, useEffect, useRef, useState } from 'react';
import {
  changedSession,
  isInvalidCredential,
  readSession,
  startCurrent,
  type ActivityPayload,
  type SessionState,
} from './api/runtimeApi.ts';
import { clearCredential, readCredential } from './credentialStore.ts';

/**
 * Bootstrap is the state whose last applied session is `ready_to_start` with a null id, which
 * the server returns only before the participation exists. A finished session also has a null
 * id and is not bootstrap.
 */
type Mode = 'bootstrap' | 'normal';

function modeOf(session: SessionState): Mode {
  return session.stage === 'ready_to_start' && session.current_activity_id == null
    ? 'bootstrap'
    : 'normal';
}

interface View {
  /** Null before entry, and after the server refused the stored credential. */
  session: SessionState | null;
  /** Content of the current activity, only after a start response was applied. */
  activity: ActivityPayload | null;
  error: unknown;
}

export interface RuntimeSession extends View {
  /** True while a session read is pending. */
  reading: boolean;
  /** True while the one start request is in flight. */
  starting: boolean;
  /** Applies the session state of a successful entry. */
  applyEntry: (session: SessionState) => void;
  /** Starts or resumes the current activity. Ignored while a start is in flight. */
  start: () => void;
  /** Call after a confirmed submission: discards older responses and reads the session. */
  confirmSubmission: () => void;
  /**
   * Call after a submission was refused because the server state moved on. Applies the session
   * state of an `activity_changed`, handles a refused credential, and otherwise reads the session.
   */
  resync: (error: unknown) => void;
}

/**
 * Participant session state with the frontend stale-response protection (design DA-1). The
 * server rejects stale requests; this hook keeps a late response from replacing the view.
 */
export function useRuntimeSession(): RuntimeSession {
  const [view, setView] = useState<View>({ session: null, activity: null, error: null });
  const [reading, setReading] = useState(() => readCredential() !== null);
  const [starting, setStarting] = useState(false);

  // Increases on every session or start request, on a confirmation and on a change of the
  // current activity. A response is applied only when its generation is still the latest.
  const generation = useRef(0);
  const expectedActivityId = useRef<string | null>(null);
  const mode = useRef<Mode>('normal');
  const stage = useRef<SessionState['stage'] | null>(null);
  const startGeneration = useRef<number | null>(null);

  const applySession = useCallback((session: SessionState) => {
    const nextId = session.current_activity_id ?? null;
    if (nextId !== expectedActivityId.current) {
      generation.current += 1;
    }
    expectedActivityId.current = nextId;
    mode.current = modeOf(session);
    stage.current = session.stage;
    setView({ session, activity: null, error: null });
  }, []);

  const applyFailure = useCallback(
    (error: unknown) => {
      const session = changedSession(error);
      if (session) {
        // Replace the state with the server's and never retry with the old id.
        applySession(session);
        return;
      }
      if (isInvalidCredential(error)) {
        clearCredential();
        expectedActivityId.current = null;
        mode.current = 'normal';
        stage.current = null;
        setView({ session: null, activity: null, error });
        return;
      }
      setView((current) => ({ ...current, error }));
    },
    [applySession],
  );

  const endStart = useCallback((requestGeneration: number) => {
    if (startGeneration.current === requestGeneration) {
      startGeneration.current = null;
      setStarting(false);
    }
  }, []);

  const start = useCallback(() => {
    if (startGeneration.current !== null) {
      return;
    }
    if (stage.current !== 'ready_to_start' && stage.current !== 'in_progress') {
      return;
    }
    generation.current += 1;
    const requestGeneration = generation.current;
    const sentId = expectedActivityId.current;
    const sentInBootstrap = mode.current === 'bootstrap' && sentId === null;
    startGeneration.current = requestGeneration;
    setStarting(true);

    startCurrent(sentId).then(
      (payload) => {
        endStart(requestGeneration);
        if (requestGeneration !== generation.current) {
          return;
        }
        const applies =
          sentInBootstrap && mode.current === 'bootstrap'
            ? Boolean(payload.activity_id) && payload.position === 1
            : expectedActivityId.current !== null &&
              payload.activity_id === expectedActivityId.current;
        if (!applies) {
          return;
        }
        if (payload.activity_id !== expectedActivityId.current) {
          generation.current += 1;
        }
        expectedActivityId.current = payload.activity_id;
        mode.current = 'normal';
        stage.current = 'in_progress';
        setView({
          session: {
            stage: 'in_progress',
            current_activity_id: payload.activity_id,
            position: payload.position,
            total: payload.total,
            activity_state: 'in_progress',
          },
          activity: payload,
          error: null,
        });
      },
      (error: unknown) => {
        endStart(requestGeneration);
        if (requestGeneration === generation.current) {
          applyFailure(error);
        }
      },
    );
  }, [applyFailure, endStart]);

  // Callers set `reading`; on mount it already starts true when a credential is stored.
  const readAndApplySession = useCallback(() => {
    generation.current += 1;
    const requestGeneration = generation.current;
    readSession().then(
      (session) => {
        if (requestGeneration !== generation.current) {
          return;
        }
        setReading(false);
        applySession(session);
        // Restoration: an activity already in progress is resumed, which writes nothing on
        // the server. A `ready_to_start` activity waits for the continue button.
        if (session.stage === 'in_progress') {
          start();
        }
      },
      (error: unknown) => {
        if (requestGeneration !== generation.current) {
          return;
        }
        setReading(false);
        applyFailure(error);
      },
    );
  }, [applyFailure, applySession, start]);

  const applyEntry = useCallback(
    (session: SessionState) => {
      generation.current += 1;
      startGeneration.current = null;
      setStarting(false);
      setReading(false);
      applySession(session);
    },
    [applySession],
  );

  const confirmSubmission = useCallback(() => {
    // Pending start and session responses issued before the confirmation are discarded.
    generation.current += 1;
    startGeneration.current = null;
    setStarting(false);
    setReading(true);
    // The next id comes only from the session read, never from inference.
    readAndApplySession();
  }, [readAndApplySession]);

  const resync = useCallback(
    (error: unknown) => {
      if (changedSession(error) === null && !isInvalidCredential(error)) {
        confirmSubmission();
        return;
      }
      generation.current += 1;
      startGeneration.current = null;
      setStarting(false);
      applyFailure(error);
    },
    [applyFailure, confirmSubmission],
  );

  useEffect(() => {
    if (readCredential() !== null) {
      readAndApplySession();
    }
  }, [readAndApplySession]);

  return { ...view, reading, starting, applyEntry, start, confirmSubmission, resync };
}
