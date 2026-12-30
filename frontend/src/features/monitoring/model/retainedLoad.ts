/**
 * State of one retained load. A retained value is replaced as a whole or kept as a whole, so its
 * original read time survives any number of failed refreshes (11.4, DG-14).
 */
export interface RetainedState<T> {
  key: string;
  generation: number;
  inFlight: boolean;
  retained: T | null;
  /** The latest refresh failed. With a retained value that makes the value stale. */
  failed: boolean;
  error: unknown;
}

export type RetainedAction<T> =
  | { type: 'reset'; key: string }
  | { type: 'start'; key: string; generation: number }
  | { type: 'success'; key: string; generation: number; data: T }
  /** `definitive`: the server rejected the context itself, so nothing retained may stay. */
  | { type: 'failure'; key: string; generation: number; error: unknown; definitive?: boolean };

export type Load<T> =
  | { kind: 'loading' }
  | { kind: 'error'; error: unknown }
  | { kind: 'ready'; data: T; stale: boolean };

export function initialRetainedState<T>(key: string): RetainedState<T> {
  return { key, generation: 0, inFlight: false, retained: null, failed: false, error: null };
}

/**
 * A response applies only when its key is the current key and its generation is the latest, so a
 * late response of an earlier refresh or of another experiment is dropped (11.9, 11.10).
 */
export function retainedReducer<T>(
  state: RetainedState<T>,
  action: RetainedAction<T>,
): RetainedState<T> {
  if (action.type === 'reset') {
    return { ...initialRetainedState<T>(action.key), generation: state.generation };
  }
  if (action.key !== state.key) {
    return state;
  }
  switch (action.type) {
    case 'start':
      // One refresh at a time (11.11).
      if (state.inFlight) {
        return state;
      }
      return {
        ...state,
        generation: action.generation,
        inFlight: true,
        failed: state.retained === null ? false : state.failed,
      };
    case 'success':
      return action.generation !== state.generation
        ? state
        : { ...state, inFlight: false, retained: action.data, failed: false, error: null };
    case 'failure':
      return action.generation !== state.generation
        ? state
        : {
            ...state,
            inFlight: false,
            retained: action.definitive ? null : state.retained,
            failed: true,
            error: action.error,
          };
  }
}

/** Selects what the view may show for `key`. Data stored for another key is never selected. */
export function selectLoad<T>(state: RetainedState<T>, key: string): Load<T> {
  if (state.key !== key) {
    return { kind: 'loading' };
  }
  if (state.retained !== null) {
    return { kind: 'ready', data: state.retained, stale: state.failed };
  }
  if (state.failed && !state.inFlight) {
    return { kind: 'error', error: state.error };
  }
  return { kind: 'loading' };
}
