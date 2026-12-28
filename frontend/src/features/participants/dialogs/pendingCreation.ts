/**
 * The provisional pending-creation metadata (DD-11, approved for synthetic V1 only, DG-06).
 * One `sessionStorage` entry per experiment holding exactly the experiment id, the request id and
 * the requested path id. Never a code, credential, confirmation, participant record or search text.
 */
export interface PendingCreation {
  experiment_id: string;
  request_id: string;
  path_id: string | null;
}

export type PendingRead =
  | { kind: 'none' }
  | { kind: 'found'; entry: PendingCreation }
  /** The stored value was malformed, foreign or oversized and was removed. */
  | { kind: 'discarded' }
  /** Storage is missing or throws, so the page-memory fallback applies. */
  | { kind: 'unavailable' };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
/** Three UUIDs and the keys fit well below this. Anything larger is not our entry. */
const MAX_VALUE_LENGTH = 512;
const KEYS = ['experiment_id', 'path_id', 'request_id'];

export function pendingCreationKey(experimentId: string): string {
  return `participants:pending-creation:v1:${experimentId}`;
}

function store(): Storage | null {
  try {
    return globalThis.sessionStorage ?? null;
  } catch {
    return null;
  }
}

function parseEntry(raw: string, experimentId: string): PendingCreation | null {
  if (raw.length > MAX_VALUE_LENGTH) return null;
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }
  if (typeof value !== 'object' || value === null || Array.isArray(value)) return null;
  const record = value as Record<string, unknown>;
  if (Object.keys(record).sort().join() !== KEYS.join()) return null;
  const { experiment_id: experiment, request_id: requestId, path_id: pathId } = record;
  if (experiment !== experimentId) return null;
  if (typeof requestId !== 'string' || !UUID.test(requestId)) return null;
  if (pathId !== null && (typeof pathId !== 'string' || !UUID.test(pathId))) return null;
  return { experiment_id: experiment, request_id: requestId, path_id: pathId };
}

/** Only reads, validates and removes a bad value. It never sends anything. */
export function readPendingCreation(experimentId: string): PendingRead {
  try {
    const storage = store();
    if (storage === null) return { kind: 'unavailable' };
    const key = pendingCreationKey(experimentId);
    const raw = storage.getItem(key);
    if (raw === null) return { kind: 'none' };
    const entry = parseEntry(raw, experimentId);
    if (entry !== null) return { kind: 'found', entry };
    storage.removeItem(key);
    return { kind: 'discarded' };
  } catch {
    return { kind: 'unavailable' };
  }
}

/** Returns false when the write failed, so that the caller continues from page memory. */
export function writePendingCreation(entry: PendingCreation): boolean {
  try {
    const storage = store();
    if (storage === null) return false;
    const value: PendingCreation = {
      experiment_id: entry.experiment_id,
      request_id: entry.request_id,
      path_id: entry.path_id,
    };
    storage.setItem(pendingCreationKey(entry.experiment_id), JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

/** A failed clear is harmless: the leftover entry reconciles to a 200 replay on the next retry. */
export function clearPendingCreation(experimentId: string): void {
  try {
    store()?.removeItem(pendingCreationKey(experimentId));
  } catch {
    // Treated like unavailable storage.
  }
}
