import { describe, expect, it } from 'vitest';
import {
  initialRetainedState,
  retainedReducer,
  selectLoad,
  type RetainedAction,
  type RetainedState,
} from './retainedLoad.ts';
import { nextEarlierStates } from './earlierStates.ts';
import type { MonitoringOverview, RosterRow } from '../api/monitoringApi.ts';

type Data = { marker: string };

function apply(
  actions: RetainedAction<Data>[],
  start: RetainedState<Data> = initialRetainedState<Data>('e1'),
): RetainedState<Data> {
  return actions.reduce(retainedReducer<Data>, start);
}

describe('retained load reducer (FT-1)', () => {
  it('has no data and no error before the first response', () => {
    const state = apply([{ type: 'start', key: 'e1', generation: 1 }]);
    expect(selectLoad(state, 'e1')).toEqual({ kind: 'loading' });
  });

  it('gives an error and no data when nothing was retained', () => {
    const state = apply([
      { type: 'start', key: 'e1', generation: 1 },
      { type: 'failure', key: 'e1', generation: 1, error: 'boom' },
    ]);
    expect(selectLoad(state, 'e1')).toEqual({ kind: 'error', error: 'boom' });
  });

  it('keeps the retained value whole and stale over repeated failures', () => {
    const first: Data = { marker: 't1' };
    const state = apply([
      { type: 'start', key: 'e1', generation: 1 },
      { type: 'success', key: 'e1', generation: 1, data: first },
      { type: 'start', key: 'e1', generation: 2 },
      { type: 'failure', key: 'e1', generation: 2, error: 'x' },
      { type: 'start', key: 'e1', generation: 3 },
      { type: 'failure', key: 'e1', generation: 3, error: 'y' },
    ]);
    const load = selectLoad(state, 'e1');
    expect(load).toEqual({ kind: 'ready', data: first, stale: true });
    // The very same object: the original provenance is carried forward, not rebuilt.
    expect(load.kind === 'ready' && load.data).toBe(first);
  });

  it('replaces the value as a whole and clears the stale mark on success', () => {
    const state = apply([
      { type: 'start', key: 'e1', generation: 1 },
      { type: 'success', key: 'e1', generation: 1, data: { marker: 't1' } },
      { type: 'start', key: 'e1', generation: 2 },
      { type: 'failure', key: 'e1', generation: 2, error: 'x' },
      { type: 'start', key: 'e1', generation: 3 },
      { type: 'success', key: 'e1', generation: 3, data: { marker: 't3' } },
    ]);
    expect(selectLoad(state, 'e1')).toEqual({
      kind: 'ready',
      data: { marker: 't3' },
      stale: false,
    });
  });

  it('starts only one refresh at a time', () => {
    const running = apply([{ type: 'start', key: 'e1', generation: 1 }]);
    expect(retainedReducer(running, { type: 'start', key: 'e1', generation: 2 })).toBe(running);
  });

  it('applies only the newest generation', () => {
    const state = apply([
      { type: 'start', key: 'e1', generation: 2 },
      { type: 'success', key: 'e1', generation: 1, data: { marker: 'late' } },
    ]);
    expect(selectLoad(state, 'e1')).toEqual({ kind: 'loading' });
  });

  it('never selects or accepts data of another key', () => {
    const loaded = apply([
      { type: 'start', key: 'e1', generation: 1 },
      { type: 'success', key: 'e1', generation: 1, data: { marker: 't1' } },
    ]);
    expect(selectLoad(loaded, 'e2')).toEqual({ kind: 'loading' });
    const switched = apply(
      [
        { type: 'reset', key: 'e2' },
        { type: 'start', key: 'e2', generation: 2 },
        { type: 'success', key: 'e1', generation: 2, data: { marker: 'old context' } },
      ],
      loaded,
    );
    expect(selectLoad(switched, 'e2')).toEqual({ kind: 'loading' });
    expect(selectLoad(switched, 'e1')).toEqual({ kind: 'loading' });
  });
});

function row(id: string, value: RosterRow['state']['value'], reason?: string): RosterRow {
  return {
    participant_id: id,
    state: { value, reason, missing_evidence: [], conflicts: [], possible_read_skew: false },
    inputs: { progress: { status: 'current', read_marker: `progress-${value}` } },
  } as unknown as RosterRow;
}

const overview = (marker: string) =>
  ({ snapshot: { read_marker: marker } }) as unknown as MonitoringOverview;

describe('earlier states (DG-14)', () => {
  it('keeps the last successfully read state and its original time over repeated failures', () => {
    const first = nextEarlierStates(new Map(), overview('t1'), [row('p1', 'in_progress')]);
    expect(first.get('p1')).toEqual({ state: 'in_progress', readMarker: 'progress-in_progress' });
    const failed = row('p1', 'unknown', 'progress_read_failed');
    const second = nextEarlierStates(first, overview('t2'), [failed]);
    const third = nextEarlierStates(second, overview('t3'), [failed]);
    expect(third.get('p1')).toEqual(first.get('p1'));
  });

  it('has no earlier state when nothing was read before', () => {
    const map = nextEarlierStates(new Map(), overview('t1'), [
      row('p1', 'unknown', 'progress_read_failed'),
    ]);
    expect(map.has('p1')).toBe(false);
  });

  it('replaces the earlier state as a whole after a successful read', () => {
    const first = nextEarlierStates(new Map(), overview('t1'), [row('p1', 'in_progress')]);
    const next = nextEarlierStates(first, overview('t2'), [row('p1', 'completed')]);
    expect(next.get('p1')?.state).toBe('completed');
  });

  /** An unknown state after successful reads, for example every activity done and no finish value. */
  function unknownRow(changes: { missing?: string[]; conflicts?: string[]; plan?: string } = {}) {
    return {
      participant_id: 'p1',
      state: {
        value: 'unknown',
        reason: changes.conflicts ? 'conflicting' : 'evidence_insufficient',
        missing_evidence: changes.missing ?? ['participation_end_reported_by_runtime'],
        conflicts: changes.conflicts ?? [],
        possible_read_skew: false,
      },
      inputs: {
        plan: { status: changes.plan ?? 'current' },
        progress: { status: 'current', read_marker: 'progress-unknown' },
        submissions: { status: 'current' },
      },
    } as unknown as RosterRow;
  }
  const failedRow = row('p1', 'unknown', 'progress_read_failed');

  it('keeps a consistent unknown as the earlier state, not the known state before it', () => {
    const first = nextEarlierStates(new Map(), overview('t1'), [row('p1', 'in_progress')]);
    const second = nextEarlierStates(first, overview('t2'), [unknownRow()]);
    const third = nextEarlierStates(second, overview('t3'), [failedRow]);
    expect(third.get('p1')).toEqual({ state: 'unknown', readMarker: 'progress-unknown' });
  });

  it.each([
    ['a contradiction', { conflicts: ['rows_and_submissions_disagree'], missing: [] }],
    ['withheld records', { missing: ['clean_read'] }],
    ['a foreign envelope', { missing: ['progress_envelope_match'] }],
    ['unread submissions', { missing: ['submissions_read'] }],
    ['an unread plan', { plan: 'unavailable' }],
  ])('does not take an unknown state from %s as an earlier state', (_name, changes) => {
    const first = nextEarlierStates(new Map(), overview('t1'), [row('p1', 'in_progress')]);
    const second = nextEarlierStates(first, overview('t2'), [unknownRow(changes)]);
    expect(second.get('p1')).toEqual(first.get('p1'));
  });
});
