// @vitest-environment jsdom
import { act, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../shared/api/index.ts';
import {
  readSession,
  startCurrent,
  type ActivityPayload,
  type SessionState,
} from './api/runtimeApi.ts';
import { storeCredential } from './credentialStore.ts';
import { useRuntimeSession } from './useRuntimeSession.ts';

vi.mock('./api/runtimeApi.ts', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./api/runtimeApi.ts')>()),
  readSession: vi.fn(),
  startCurrent: vi.fn(),
}));

const readSessionMock = vi.mocked(readSession);
const startMock = vi.mocked(startCurrent);

afterEach(() => {
  readSessionMock.mockReset();
  startMock.mockReset();
  sessionStorage.clear();
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const bootstrap: SessionState = {
  stage: 'ready_to_start',
  current_activity_id: null,
  position: null,
  total: null,
  activity_state: null,
};
const finished: SessionState = {
  stage: 'finished',
  current_activity_id: null,
  position: null,
  total: null,
  activity_state: null,
};
function ready(id: string, position: number): SessionState {
  return {
    stage: 'ready_to_start',
    current_activity_id: id,
    position,
    total: 3,
    activity_state: 'not_started',
  };
}
function inProgress(id: string, position: number): SessionState {
  return { ...ready(id, position), stage: 'in_progress', activity_state: 'in_progress' };
}
function payload(id: string, position: number): ActivityPayload {
  return {
    activity_id: id,
    position,
    total: 3,
    instructions: 'הוראות',
    content: { task_type: 'plain_text', schema_version: 1 },
  };
}

/** Queues one pending start response per call and returns the controls in call order. */
function pendingStarts() {
  const calls: ReturnType<typeof deferred<ActivityPayload>>[] = [];
  startMock.mockImplementation(() => {
    const next = deferred<ActivityPayload>();
    calls.push(next);
    return next.promise;
  });
  return calls;
}

function pendingReads() {
  const calls: ReturnType<typeof deferred<SessionState>>[] = [];
  readSessionMock.mockImplementation(() => {
    const next = deferred<SessionState>();
    calls.push(next);
    return next.promise;
  });
  return calls;
}

function renderSession() {
  return renderHook(() => useRuntimeSession());
}

describe('useRuntimeSession bootstrap exception', () => {
  it('applies the first start response for position 1 in bootstrap mode', async () => {
    const starts = pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(bootstrap));
    act(() => result.current.start());
    expect(startMock).toHaveBeenCalledWith(null);
    await act(async () => starts[0].resolve(payload('a1', 1)));
    expect(result.current.activity?.activity_id).toBe('a1');
    expect(result.current.session?.stage).toBe('in_progress');
  });

  it('discards a first start response of an older generation', async () => {
    const starts = pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(bootstrap));
    act(() => result.current.start());
    act(() => result.current.applyEntry(bootstrap));
    await act(async () => starts[0].resolve(payload('a1', 1)));
    expect(result.current.activity).toBeNull();
    expect(result.current.session).toEqual(bootstrap);
  });

  it('discards a first start response for a position other than 1', async () => {
    const starts = pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(bootstrap));
    act(() => result.current.start());
    await act(async () => starts[0].resolve(payload('a2', 2)));
    expect(result.current.activity).toBeNull();
    expect(result.current.session).toEqual(bootstrap);
  });

  it('discards a first start response after leaving bootstrap mode', async () => {
    const starts = pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(bootstrap));
    act(() => result.current.start());
    act(() => result.current.applyEntry(ready('a1', 1)));
    await act(async () => starts[0].resolve(payload('x1', 1)));
    expect(result.current.activity).toBeNull();
    expect(result.current.session).toEqual(ready('a1', 1));
  });

  it('discards a first start response once the session is finished with a null id', async () => {
    const starts = pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(bootstrap));
    act(() => result.current.start());
    act(() => result.current.applyEntry(finished));
    await act(async () => starts[0].resolve(payload('a1', 1)));
    expect(result.current.activity).toBeNull();
    expect(result.current.session).toEqual(finished);
    act(() => result.current.start());
    expect(startMock).toHaveBeenCalledTimes(1);
  });

  it('discards a position 1 response to a request that carried an id', async () => {
    const starts = pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(ready('a1', 1)));
    act(() => result.current.start());
    expect(startMock).toHaveBeenCalledWith('a1');
    await act(async () => starts[0].resolve(payload('b1', 1)));
    expect(result.current.activity).toBeNull();
  });
});

describe('useRuntimeSession stale-response protection', () => {
  it('keeps a late start response for activity N from replacing the view after its confirmation', async () => {
    const starts = pendingStarts();
    const reads = pendingReads();
    const { result } = renderSession();
    act(() => result.current.applyEntry(ready('a1', 1)));
    act(() => result.current.start());
    await act(async () => starts[0].resolve(payload('a1', 1)));
    expect(result.current.activity?.activity_id).toBe('a1');

    act(() => result.current.start());
    act(() => result.current.confirmSubmission());
    await act(async () => reads[0].resolve(ready('a2', 2)));
    await act(async () => starts[1].resolve(payload('a1', 1)));

    expect(result.current.activity).toBeNull();
    expect(result.current.session).toEqual(ready('a2', 2));
    act(() => result.current.start());
    expect(startMock).toHaveBeenLastCalledWith('a2');
  });

  it('ignores a session response of an older generation', async () => {
    const reads = pendingReads();
    const { result } = renderSession();
    act(() => result.current.applyEntry(ready('a1', 1)));
    act(() => result.current.confirmSubmission());
    act(() => result.current.confirmSubmission());
    await act(async () => reads[1].resolve(ready('a3', 3)));
    await act(async () => reads[0].resolve(ready('a2', 2)));
    expect(result.current.session).toEqual(ready('a3', 3));
  });

  it('sends one start request for a double click', () => {
    pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(ready('a1', 1)));
    act(() => {
      result.current.start();
      result.current.start();
    });
    expect(startMock).toHaveBeenCalledTimes(1);
    expect(result.current.starting).toBe(true);
  });

  it('replaces its state on activity_changed and does not retry with the old id', async () => {
    const starts = pendingStarts();
    const { result } = renderSession();
    act(() => result.current.applyEntry(ready('a1', 1)));
    act(() => result.current.start());
    await act(async () =>
      starts[0].reject(
        new ApiError({
          kind: 'http',
          status: 409,
          detail: { code: 'activity_changed', session: ready('a2', 2) },
        }),
      ),
    );
    expect(result.current.session).toEqual(ready('a2', 2));
    expect(result.current.activity).toBeNull();
    expect(startMock).toHaveBeenCalledTimes(1);
    expect(result.current.starting).toBe(false);
  });

  it('resumes an activity in progress after a reload with the id from the session', async () => {
    storeCredential('token');
    const reads = pendingReads();
    const starts = pendingStarts();
    const { result } = renderSession();
    await act(async () => reads[0].resolve(inProgress('a2', 2)));
    expect(startMock).toHaveBeenCalledWith('a2');
    await act(async () => starts[0].resolve(payload('a2', 2)));
    expect(result.current.activity?.activity_id).toBe('a2');
  });

  it('waits for the continue button when the restored activity has not started', async () => {
    storeCredential('token');
    const reads = pendingReads();
    renderSession();
    await act(async () => reads[0].resolve(ready('a2', 2)));
    expect(startMock).not.toHaveBeenCalled();
  });
});
