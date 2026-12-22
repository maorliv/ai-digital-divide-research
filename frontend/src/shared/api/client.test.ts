import { afterEach, describe, expect, it, vi } from 'vitest';

import { apiRequest } from './client.ts';
import { setBearerTokenProvider } from './credentials.ts';
import {
  ApiError,
  getErrorMessage,
  networkErrorMessage,
  registerErrorMessages,
  serverErrorMessage,
} from './errors.ts';

function stubFetch(response: Response | Error) {
  const fetchMock = vi.fn(() =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response),
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

async function rejection(promise: Promise<unknown>): Promise<ApiError> {
  const error = await promise.then(
    () => null,
    (e: unknown) => e,
  );
  expect(error).toBeInstanceOf(ApiError);
  return error as ApiError;
}

afterEach(() => {
  vi.unstubAllGlobals();
  setBearerTokenProvider(null);
});

describe('apiRequest', () => {
  it('sends JSON under the API base path and returns the parsed body', async () => {
    const fetchMock = stubFetch(jsonResponse(200, { id: 'a' }));

    const result = await apiRequest<{ id: string }>('POST', '/things', {
      body: { name: 'x' },
      query: { page: 2, filter: undefined },
    });

    expect(result).toEqual({ id: 'a' });
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/v1/things?page=2');
    expect(init.body).toBe('{"name":"x"}');
    const headers = init.headers as Headers;
    expect(headers.get('Content-Type')).toBe('application/json');
    expect(headers.has('Authorization')).toBe(false);
  });

  it('attaches the registered credential as a bearer header', async () => {
    const fetchMock = stubFetch(new Response(null, { status: 204 }));
    setBearerTokenProvider(() => 'token-1');

    await expect(apiRequest('GET', '/session')).resolves.toBeUndefined();

    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect((init.headers as Headers).get('Authorization')).toBe('Bearer token-1');
  });

  it('maps a registered domain error code to its Hebrew message', async () => {
    registerErrorMessages({ EXPERIMENT_FROZEN: 'הניסוי נעול לעריכה.' });
    stubFetch(jsonResponse(409, { detail: { code: 'EXPERIMENT_FROZEN' } }));

    const error = await rejection(apiRequest('PUT', '/experiments/1'));

    expect(error.kind).toBe('http');
    expect(error.status).toBe(409);
    expect(error.code).toBe('EXPERIMENT_FROZEN');
    expect(getErrorMessage(error)).toBe('הניסוי נעול לעריכה.');
  });

  it('keeps the FastAPI validation issues of a 422 response', async () => {
    const issue = { loc: ['body', 'name'], msg: 'Field required', type: 'missing' };
    stubFetch(jsonResponse(422, { detail: [issue] }));

    const error = await rejection(apiRequest('POST', '/experiments', { body: {} }));

    expect(error.code).toBeNull();
    expect(error.validationIssues).toEqual([issue]);
  });

  it('reports network failures and server errors with Hebrew messages', async () => {
    stubFetch(new TypeError('Failed to fetch'));
    const networkError = await rejection(apiRequest('GET', '/x'));
    expect(networkError.kind).toBe('network');
    expect(getErrorMessage(networkError)).toBe(networkErrorMessage);

    stubFetch(new Response('Bad gateway', { status: 502 }));
    const serverError = await rejection(apiRequest('GET', '/x'));
    expect(serverError.status).toBe(502);
    expect(getErrorMessage(serverError)).toBe(serverErrorMessage);
  });

  it('distinguishes an aborted request', async () => {
    stubFetch(new DOMException('The operation was aborted.', 'AbortError'));

    const error = await rejection(apiRequest('GET', '/x'));

    expect(error.kind).toBe('aborted');
  });
});
