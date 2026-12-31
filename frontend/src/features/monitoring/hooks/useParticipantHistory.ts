import { useCallback } from 'react';
import { readParticipantHistory, type ParticipantHistory } from '../api/monitoringApi.ts';
import type { Load } from '../model/retainedLoad.ts';
import { useRetainedLoad } from './useRetainedLoad.ts';

/** A response that cannot be applied. It is shown as a failed history, never as an empty one. */
export class HistoryReadError extends Error {
  constructor(reason: 'wrong_experiment' | 'wrong_participant' | 'wrong_generation') {
    super(`Participant history rejected (${reason})`);
    this.name = 'HistoryReadError';
  }
}

/**
 * Reads the conversation history of one participant, in memory only. It is its own load: a
 * failure here leaves the detail untouched (12.1). The caller mounts it only after the detail
 * returned the full scope, so Minimum V1 never makes this request.
 */
export function useParticipantHistory(
  experimentId: string,
  participantId: string,
): { load: Load<ParticipantHistory>; refreshing: boolean; refresh: () => void } {
  const fetcher = useCallback(
    async (signal: AbortSignal, generation: number) => {
      const history = await readParticipantHistory(experimentId, participantId, signal, generation);
      if (history.experiment_id.toLowerCase() !== experimentId.toLowerCase()) {
        throw new HistoryReadError('wrong_experiment');
      }
      if (history.participant_id.toLowerCase() !== participantId.toLowerCase()) {
        throw new HistoryReadError('wrong_participant');
      }
      if (history.snapshot.request_generation !== generation) {
        throw new HistoryReadError('wrong_generation');
      }
      return history;
    },
    [experimentId, participantId],
  );
  return useRetainedLoad<ParticipantHistory>(`history/${experimentId}/${participantId}`, fetcher);
}
