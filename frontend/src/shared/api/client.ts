import { currentBearerToken } from './credentials.ts';
import { ApiError } from './errors.ts';

export const API_BASE_PATH = '/api/v1';

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export interface RequestOptions {
  /** JSON-serializable request body. */
  body?: unknown;
  /** Query parameters; undefined values are left out. */
  query?: Record<string, string | number | boolean | undefined>;
  /** Extra request headers, for example `Idempotency-Key`. The bearer header is set here. */
  headers?: Record<string, string>;
  signal?: AbortSignal;
}

/**
 * Executes one request against the backend API. Resolves with the parsed JSON body
 * (undefined for an empty response) and rejects with an ApiError for every failure.
 * `T` is a response type from `./generated/schema.ts`.
 */
export async function apiRequest<T>(
  method: HttpMethod,
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const headers = new Headers({ ...options.headers, Accept: 'application/json' });
  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json');
  }
  const token = currentBearerToken();
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (cause) {
    const aborted = cause instanceof DOMException && cause.name === 'AbortError';
    throw new ApiError({ kind: aborted ? 'aborted' : 'network', cause });
  }

  const payload = await readJson(response);
  if (!response.ok) {
    const detail =
      payload && typeof payload === 'object' ? (payload as { detail?: unknown }).detail : undefined;
    throw new ApiError({ kind: 'http', status: response.status, detail });
  }
  return payload as T;
}

function buildUrl(path: string, query: RequestOptions['query']): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined) {
      params.set(key, String(value));
    }
  }
  const search = params.toString();
  return `${API_BASE_PATH}${path}${search ? `?${search}` : ''}`;
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    return undefined;
  }
  try {
    return JSON.parse(text);
  } catch (cause) {
    throw new ApiError({ kind: 'http', status: response.status, cause });
  }
}
