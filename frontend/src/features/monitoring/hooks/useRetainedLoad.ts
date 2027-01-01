import { useCallback, useEffect, useLayoutEffect, useReducer, useRef } from 'react';
import {
  initialRetainedState,
  retainedReducer,
  selectLoad,
  type Load,
  type RetainedState,
} from '../model/retainedLoad.ts';

/** `previous` is the value retained for the same key, or null. `generation` is echoed by the server. */
export type Fetcher<T> = (
  signal: AbortSignal,
  generation: number,
  previous: T | null,
) => Promise<T>;

/**
 * Reads one context in memory only. The read starts when the key changes and again only on an
 * explicit refresh: nothing refreshes by itself. A refresh while another is running does nothing.
 * An error for which `isDefinitive` is true also drops the retained value.
 */
export function useRetainedLoad<T>(
  key: string,
  fetcher: Fetcher<T>,
  isDefinitive?: (error: unknown) => boolean,
): { load: Load<T>; refreshing: boolean; refresh: () => void } {
  const [state, dispatch] = useReducer(retainedReducer<T>, key, initialRetainedState<T>);
  const stateRef = useRef<RetainedState<T>>(state);
  const fetcherRef = useRef(fetcher);
  const isDefinitiveRef = useRef(isDefinitive);
  const generationRef = useRef(0);
  const inFlightRef = useRef(false);
  const controllerRef = useRef<AbortController | null>(null);
  // In the same commit: a refresh pressed right after new data shows must see that data.
  useLayoutEffect(() => {
    stateRef.current = state;
    fetcherRef.current = fetcher;
    isDefinitiveRef.current = isDefinitive;
  });

  const run = useCallback(() => {
    if (inFlightRef.current) {
      return;
    }
    inFlightRef.current = true;
    generationRef.current += 1;
    const generation = generationRef.current;
    const controller = new AbortController();
    controllerRef.current = controller;
    const previous = stateRef.current.key === key ? stateRef.current.retained : null;
    dispatch({ type: 'start', key, generation });
    fetcherRef
      .current(controller.signal, generation, previous)
      .then((data) => {
        if (!controller.signal.aborted) {
          inFlightRef.current = false;
          dispatch({ type: 'success', key, generation, data });
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          inFlightRef.current = false;
          const definitive = isDefinitiveRef.current?.(error) ?? false;
          dispatch({ type: 'failure', key, generation, error, definitive });
        }
      });
  }, [key]);

  useEffect(() => {
    dispatch({ type: 'reset', key });
    run();
    return () => {
      controllerRef.current?.abort();
      inFlightRef.current = false;
    };
  }, [key, run]);

  return {
    load: selectLoad(state, key),
    refreshing: state.key === key && state.inFlight,
    refresh: run,
  };
}
