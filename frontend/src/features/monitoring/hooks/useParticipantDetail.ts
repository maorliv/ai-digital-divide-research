import { useCallback } from 'react';
import { ApiError, getErrorMessage } from '../../../shared/api/index.ts';
import { readParticipantDetail, type ParticipantDetail } from '../api/monitoringApi.ts';
import { messageCatalog } from '../messages.he.ts';
import { nextEarlierStates, type EarlierState } from '../model/earlierStates.ts';
import type { Load } from '../model/retainedLoad.ts';
import { useRetainedLoad } from './useRetainedLoad.ts';

/** One applied response with the earlier state carried over from the responses before it. */
export interface DetailSnapshot {
  detail: ParticipantDetail;
  earlier: ReadonlyMap<string, EarlierState>;
}

/** A response that cannot be applied. It is a read problem and never an empty detail. */
export class DetailReadError extends Error {
  readonly reason: 'wrong_experiment' | 'wrong_participant' | 'wrong_generation';
  constructor(reason: DetailReadError['reason']) {
    super(`Participant detail rejected (${reason})`);
    this.name = 'DetailReadError';
    this.reason = reason;
  }
}

/** Only the server's answer for an unknown or foreign participant is "not found". */
export function isParticipantNotFound(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    error.status === 404 &&
    error.code?.toLowerCase() === 'participant_not_in_experiment'
  );
}

/** A failed read is a read problem with a retry. It never reads as an unknown participant. */
export function detailErrorMessage(error: unknown): string {
  if (error instanceof DetailReadError) {
    return messageCatalog['MC-13'];
  }
  return getErrorMessage(error);
}

/**
 * Reads one participant's detail, in memory only, on open and on the refresh control. It does not
 * read the roster. A response of another experiment, participant or refresh is rejected, and an
 * earlier response stays as stale data. A definitive "not in this experiment" drops it (rule 10).
 */
export function useParticipantDetail(
  experimentId: string,
  participantId: string,
): { load: Load<DetailSnapshot>; refreshing: boolean; refresh: () => void } {
  const fetcher = useCallback(
    async (signal: AbortSignal, generation: number, previous: DetailSnapshot | null) => {
      const detail = await readParticipantDetail(experimentId, participantId, signal, generation);
      if (detail.experiment_id.toLowerCase() !== experimentId.toLowerCase()) {
        throw new DetailReadError('wrong_experiment');
      }
      if (detail.participant_id.toLowerCase() !== participantId.toLowerCase()) {
        throw new DetailReadError('wrong_participant');
      }
      if (detail.snapshot.request_generation !== generation) {
        throw new DetailReadError('wrong_generation');
      }
      const kept: ReadonlyMap<string, EarlierState> = previous?.earlier ?? new Map();
      return {
        detail,
        earlier: detail.participant ? nextEarlierStates(kept, detail, [detail.participant]) : kept,
      };
    },
    [experimentId, participantId],
  );
  return useRetainedLoad<DetailSnapshot>(
    `${experimentId}/${participantId}`,
    fetcher,
    isParticipantNotFound,
  );
}
