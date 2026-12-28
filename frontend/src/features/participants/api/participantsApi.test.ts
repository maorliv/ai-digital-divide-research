import { afterEach, expect, it, vi } from 'vitest';
import { CREATION_TIMEOUT_MS, createParticipant } from './participantsApi.ts';

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it('ends a creation request that never answers, as an outcome without an HTTP status', async () => {
  const timeout = new AbortController();
  const limit = vi.spyOn(AbortSignal, 'timeout').mockReturnValue(timeout.signal);
  // A server that keeps the connection open and never answers.
  vi.stubGlobal(
    'fetch',
    (_url: string, init: RequestInit) =>
      new Promise((_resolve, reject) => {
        init.signal?.addEventListener('abort', () => reject(init.signal?.reason as Error));
      }),
  );
  const request = createParticipant('e1', { request_id: 'r1', path_id: null });
  timeout.abort(new DOMException('timed out', 'TimeoutError'));
  await expect(request).rejects.toMatchObject({ kind: 'network', status: null });
  expect(limit).toHaveBeenCalledWith(CREATION_TIMEOUT_MS);
});
