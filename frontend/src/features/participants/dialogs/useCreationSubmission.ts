import { useRef, useState } from 'react';
import { useRevalidator } from 'react-router';
import { ApiError, getErrorMessage } from '../../../shared/api/index.ts';
import { createParticipant, type CreationResult } from '../api/participantsApi.ts';
import {
  storageUnavailableNotice,
  pendingDiscardedNotice,
  pendingRestoredNotice,
} from '../messages.he.ts';
import {
  clearPendingCreation,
  readPendingCreation,
  writePendingCreation,
} from './pendingCreation.ts';

/**
 * `confirmed`: 201 or a 200 replay. `rejected`: a definite error with nothing created.
 * `unknown`: no reply, a timeout, a network error, a server error or CREATION_NOT_CONFIRMED.
 * `conflict`: REQUEST_ID_MISMATCH, which is never retried.
 */
export type SubmissionPhase =
  'compose' | 'sending' | 'unknown' | 'confirmed' | 'rejected' | 'conflict';

/** The identity of one logical submission, fixed at its first send. */
export interface FrozenSubmission {
  requestId: string;
  pathId: string | null;
  pathName: string | null;
}

export interface CreationSubmission {
  phase: SubmissionPhase;
  frozen: FrozenSubmission | null;
  result: CreationResult | null;
  /** Central Hebrew message of the last failure, else null. */
  message: string | null;
  /** True when the last failure was CREATION_NOT_SAVED: the participant was definitely not created. */
  notSaved: boolean;
  /** Hebrew notice about restore, a discarded entry or unavailable storage, else null. */
  notice: string | null;
  /** First send of a new logical submission. Allocates the identifier. */
  send: (pathId: string | null, pathName: string | null, confirmation?: string) => void;
  /** The explicit same-request retry. Sends the frozen identifier and path, and no confirmation. */
  retry: () => void;
  /** Ends the submission after a confirmed, rejected or conflict outcome. */
  reset: () => void;
}

/** Wrapped so that tests can observe every allocation. */
export function newRequestId(): string {
  return crypto.randomUUID();
}

function isDefiniteRejection(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    error.kind === 'http' &&
    error.status !== null &&
    error.status >= 400 &&
    error.status < 500
  );
}

/**
 * Holds the pending creation of one experiment. It lives above the dialog, so closing and
 * reopening the dialog neither loses the submission nor allocates a new identifier.
 */
/**
 * A same-tab reload restores an unresolved submission from the stored metadata in the unknown
 * state. Restoring only reads. The request is sent by the explicit retry alone.
 */
export function useCreationSubmission(
  experimentId: string,
  pathNames: ReadonlyMap<string, string> = new Map(),
): CreationSubmission {
  const [restored] = useState(() => readPendingCreation(experimentId));
  const [phase, setPhase] = useState<SubmissionPhase>(
    restored.kind === 'found' ? 'unknown' : 'compose',
  );
  const [frozen, setFrozen] = useState<FrozenSubmission | null>(() =>
    restored.kind === 'found'
      ? {
          requestId: restored.entry.request_id,
          pathId: restored.entry.path_id,
          pathName:
            restored.entry.path_id === null
              ? null
              : (pathNames.get(restored.entry.path_id) ?? null),
        }
      : null,
  );
  const [notice, setNotice] = useState<string | null>(
    restored.kind === 'found'
      ? pendingRestoredNotice
      : restored.kind === 'discarded'
        ? pendingDiscardedNotice
        : null,
  );
  const [result, setResult] = useState<CreationResult | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [notSaved, setNotSaved] = useState(false);
  const busy = useRef(false);
  const revalidator = useRevalidator();

  async function transmit(
    submission: FrozenSubmission,
    confirmation: string | undefined,
  ): Promise<void> {
    if (busy.current) return;
    busy.current = true;
    setPhase('sending');
    setMessage(null);
    setNotSaved(false);
    try {
      const created = await createParticipant(experimentId, {
        request_id: submission.requestId,
        path_id: submission.pathId,
        confirmation,
      });
      clearPendingCreation(experimentId);
      setResult(created);
      setNotice(null);
      setPhase('confirmed');
      void revalidator.revalidate();
    } catch (error) {
      setMessage(getErrorMessage(error));
      if (error instanceof ApiError && error.code === 'REQUEST_ID_MISMATCH') {
        clearPendingCreation(experimentId);
        setNotice(null);
        setPhase('conflict');
        void revalidator.revalidate();
      } else if (isDefiniteRejection(error)) {
        clearPendingCreation(experimentId);
        setNotice(null);
        setPhase('rejected');
      } else {
        setNotSaved(error instanceof ApiError && error.code === 'CREATION_NOT_SAVED');
        setPhase('unknown');
      }
    } finally {
      busy.current = false;
    }
  }

  return {
    phase,
    frozen,
    result,
    message,
    notSaved,
    notice,
    send(pathId, pathName, confirmation) {
      if (phase !== 'compose' && phase !== 'rejected') return;
      const submission = { requestId: newRequestId(), pathId, pathName };
      setFrozen(submission);
      // Written before the first request, so that a reload during the request finds it.
      const stored = writePendingCreation({
        experiment_id: experimentId,
        request_id: submission.requestId,
        path_id: submission.pathId,
      });
      setNotice(stored ? null : storageUnavailableNotice);
      void transmit(submission, confirmation);
    },
    retry() {
      if (phase !== 'unknown' || frozen === null) return;
      void transmit(frozen, undefined);
    },
    reset() {
      if (phase === 'compose' || phase === 'sending' || phase === 'unknown') return;
      setPhase('compose');
      setFrozen(null);
      setResult(null);
      setMessage(null);
      setNotSaved(false);
      setNotice(null);
    },
  };
}
