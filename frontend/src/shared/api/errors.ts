export type ApiErrorKind = 'network' | 'aborted' | 'http';

/** One entry of FastAPI's standard 422 `detail` list. */
export interface ValidationIssue {
  loc: (string | number)[];
  msg: string;
  type: string;
}

/**
 * Every failed request made through the shared API layer rejects with this error.
 * `code` is the upper-snake-case `detail.code` of a domain error, when the server sent one.
 */
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string | null;
  readonly detail: unknown;
  readonly validationIssues: ValidationIssue[];

  constructor(options: {
    kind: ApiErrorKind;
    status?: number | null;
    detail?: unknown;
    cause?: unknown;
  }) {
    super(`API request failed (${options.kind}${options.status ? ` ${options.status}` : ''})`, {
      cause: options.cause,
    });
    this.name = 'ApiError';
    this.kind = options.kind;
    this.status = options.status ?? null;
    this.detail = options.detail;
    this.code = readCode(options.detail);
    this.validationIssues = options.status === 422 ? readValidationIssues(options.detail) : [];
  }
}

function readCode(detail: unknown): string | null {
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    const code = (detail as { code?: unknown }).code;
    if (typeof code === 'string') {
      return code;
    }
  }
  return null;
}

function readValidationIssues(detail: unknown): ValidationIssue[] {
  return Array.isArray(detail) ? (detail as ValidationIssue[]) : [];
}

const codeMessages = new Map<string, string>();

/**
 * Features register the Hebrew message of each domain error code their endpoints return.
 * The lookup itself stays in this one place.
 */
export function registerErrorMessages(messages: Record<string, string>): void {
  for (const [code, message] of Object.entries(messages)) {
    codeMessages.set(code, message);
  }
}

const statusMessages: Record<number, string> = {
  400: 'הבקשה אינה תקינה.',
  401: 'הכניסה אינה בתוקף. יש להיכנס מחדש.',
  403: 'אין הרשאה לבצע פעולה זו.',
  404: 'הפריט המבוקש לא נמצא.',
  409: 'הפעולה מתנגשת בשינוי אחר. יש לרענן את הדף ולנסות שוב.',
  422: 'חלק מהנתונים שנשלחו אינם תקינים. יש לבדוק את השדות ולנסות שוב.',
};

export const genericErrorMessage = 'אירעה שגיאה. יש לנסות שוב.';
export const networkErrorMessage = 'אין חיבור לשרת. יש לבדוק את החיבור ולנסות שוב.';
export const serverErrorMessage = 'אירעה תקלה בשרת. יש לנסות שוב מאוחר יותר.';

/** The Hebrew message to show the user for any error thrown by a request. */
export function getErrorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return genericErrorMessage;
  }
  if (error.kind === 'network') {
    return networkErrorMessage;
  }
  if (error.code && codeMessages.has(error.code)) {
    return codeMessages.get(error.code) as string;
  }
  if (error.status !== null && error.status >= 500) {
    return serverErrorMessage;
  }
  return (error.status !== null && statusMessages[error.status]) || genericErrorMessage;
}
