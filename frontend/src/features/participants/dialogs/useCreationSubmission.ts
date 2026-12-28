import { useRef, useState } from 'react';
import { useRevalidator } from 'react-router';
import { ApiError, getErrorMessage } from '../../../shared/api/index.ts';
import { createParticipant, type CreationResult } from '../api/participantsApi.ts';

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
export function useCreationSubmission(experimentId: string): CreationSubmission {
  const [phase, setPhase] = useState<SubmissionPhase>('compose');
  const [frozen, setFrozen] = useState<FrozenSubmission | null>(null);
  const [result, setResult] = useState<CreationResult | null>(null);
  const [message, setMessage] = useState<string | null>(null);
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
    try {
      const created = await createParticipant(experimentId, {
        request_id: submission.requestId,
        path_id: submission.pathId,
        confirmation,
      });
      setResult(created);
      setPhase('confirmed');
      void revalidator.revalidate();
    } catch (error) {
      setMessage(getErrorMessage(error));
      if (error instanceof ApiError && error.code === 'REQUEST_ID_MISMATCH') {
        setPhase('conflict');
        void revalidator.revalidate();
      } else {
        setPhase(isDefiniteRejection(error) ? 'rejected' : 'unknown');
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
    send(pathId, pathName, confirmation) {
      if (phase !== 'compose' && phase !== 'rejected') return;
      const submission = { requestId: newRequestId(), pathId, pathName };
      setFrozen(submission);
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
    },
  };
}
