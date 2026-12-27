// Only the UUID is kept, per activity, in the participant tab's sessionStorage so that a
// retry after a refresh stays idempotent. The answer text is never stored in the browser.
const KEY_PREFIX = 'runtime.submission-key.';

function storageName(activityId: string): string {
  return `${KEY_PREFIX}${activityId}`;
}

/** The stored key of this activity, or a new random UUID stored at the first submit press. */
export function getOrCreateSubmissionKey(activityId: string): string {
  const stored = sessionStorage.getItem(storageName(activityId));
  if (stored !== null) {
    return stored;
  }
  const created = crypto.randomUUID();
  sessionStorage.setItem(storageName(activityId), created);
  return created;
}

export function readSubmissionKey(activityId: string): string | null {
  return sessionStorage.getItem(storageName(activityId));
}

export function removeSubmissionKey(activityId: string): void {
  sessionStorage.removeItem(storageName(activityId));
}
