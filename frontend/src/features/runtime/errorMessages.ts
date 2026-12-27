import { ApiError, registerErrorMessages } from '../../shared/api/index.ts';

/**
 * Hebrew message per `detail.code` of the runtime routes. No message names an internal id or
 * research content, and no message claims a submission state the client does not know.
 */
export const runtimeCodeMessages: Record<string, string> = {
  unknown_code: 'הקוד לא נמצא. יש לבדוק את הקוד ולנסות שוב.',
  no_path_assigned: 'עדיין לא הוגדרו עבורך פעילויות. יש לפנות לצוות המחקר.',
  invalid_credential: 'הכניסה אינה בתוקף עוד. יש להזין את הקוד מחדש.',
  session_unavailable: 'לא ניתן לטעון את הפעילות כרגע. יש לנסות שוב.',
  content_unavailable: 'תוכן הפעילות אינו זמין כרגע. יש לנסות שוב.',
  activity_changed: 'מצב הפעילות התעדכן. מוצג המצב הנוכחי.',
  activity_not_on_path: 'הפעילות אינה זמינה. מוצג המצב הנוכחי.',
  already_submitted: 'תשובה לפעילות זו כבר נשמרה קודם לכן. מוצג המצב הנוכחי.',
  idempotency_key_reuse: 'תשובה לפעילות זו כבר נשמרה קודם לכן. מוצג המצב הנוכחי.',
  activity_closed: 'הפעילות הסתיימה ולא ניתן להגיש בה תשובה.',
  submission_not_confirmed: 'ההגשה לא אושרה. אפשר לנסות להגיש שוב.',
  submission_outcome_unknown: 'לא ידוע אם ההגשה נשמרה. אפשר לנסות להגיש שוב.',
};

registerErrorMessages(runtimeCodeMessages);

export const submissionSavedMessage = 'התשובה נשמרה בהצלחה.';

/**
 * How a failed submission attempt is handled. `retry` keeps the key and the editor. `superseded`
 * means the server state moved on: the key is removed and the session state is reloaded.
 */
export type SubmissionFailure = 'not_confirmed' | 'unknown' | 'superseded';

const supersededCodes = new Set([
  'already_submitted',
  'idempotency_key_reuse',
  'activity_changed',
  'activity_closed',
  'activity_not_on_path',
  'invalid_credential',
]);

export function classifySubmissionFailure(error: unknown): SubmissionFailure {
  const code = error instanceof ApiError ? error.code : null;
  if (code === 'submission_not_confirmed') {
    return 'not_confirmed';
  }
  if (code !== null && supersededCodes.has(code)) {
    return 'superseded';
  }
  // A missing response, an unexpected status or an unknown code says nothing about whether the
  // answer was saved.
  return 'unknown';
}

/** The retry message of a submission attempt that is neither confirmed nor superseded. */
export function submissionFailureMessage(error: unknown): string {
  return classifySubmissionFailure(error) === 'not_confirmed'
    ? runtimeCodeMessages.submission_not_confirmed
    : runtimeCodeMessages.submission_outcome_unknown;
}
