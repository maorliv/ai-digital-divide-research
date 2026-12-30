import { ApiError, getErrorMessage, registerErrorMessages } from '../../shared/api/index.ts';

/** Hebrew message per `detail.code` of the closed set returned by the researcher routes. */
export const experimentCodeMessages: Record<string, string> = {
  EXPERIMENT_FROZEN: 'הניסוי נעול לעריכה ולכן הוא במצב קריאה בלבד. הנתונים שהוזנו לא נשמרו.',
  EDIT_CONFLICT: 'הפריט עודכן בינתיים במקום אחר. יש לרענן את הדף ולנסות שוב.',
  EXPERIMENT_BUSY: 'הניסוי בשימוש כרגע. יש לנסות שוב בעוד רגע.',
  EXPERIMENT_NOT_FOUND: 'הניסוי המבוקש לא נמצא.',
  TASK_NOT_FOUND: 'המשימה המבוקשת לא נמצאה.',
  PATH_NOT_FOUND: 'מסלול הביצוע המבוקש לא נמצא.',
  TASK_VARIANT_NOT_FOUND: 'גרסת המשימה המבוקשת לא נמצאה.',
};

/** Hebrew names of the form fields, keyed by the last element of the 422 location. */
const fieldLabels: Record<string, string> = {
  name: 'שם',
  description: 'תיאור',
  instructions: 'הוראות',
  scenario: 'תרחיש',
  source_materials: 'חומרי מקור',
  content: 'תוכן',
  task_type: 'סוג המשימה',
  company: 'חברה',
  plan_name: 'שם החבילה',
  advertised_price: 'מחיר מפורסם',
  data_allowance: 'נפח גלישה',
  marketing_text: 'טקסט שיווקי',
  plan_details: 'פרטי החבילה',
  domestic_browsing: 'גלישה בארץ',
  clarifications: 'הבהרות',
  countries: 'מדינות',
};

/** Message per 422 `type`, built from the Hebrew field name so the rejected field is named. */
const issueMessages: Record<string, (field: string) => string> = {
  blank_name: (field) => `השדה "${field}" אינו יכול להיות ריק.`,
  missing: (field) => `השדה "${field}" הוא שדה חובה.`,
  string_too_long: (field) => `השדה "${field}" ארוך מדי.`,
  duplicate_name: (field) => `השדה "${field}" כבר קיים. יש לבחור שם אחר.`,
  unknown_task_type: (field) => `השדה "${field}" מכיל סוג לא מוכר.`,
  task_type_mismatch: (field) => `השדה "${field}" אינו תואם לסוג המשימה.`,
  extra_forbidden: (field) => `השדה "${field}" אינו מותר בבקשה זו.`,
};

const genericFieldMessage = (field: string) => `הערך בשדה "${field}" אינו תקין.`;

export interface FieldError {
  /** Location of the rejected field below the request body, for example `content.source_materials`. */
  path: string;
  /** Name of the form field the message belongs to: the last element of the location. */
  field: string;
  message: string;
}

/** The field name, with the position for an item of a list, for example `countries.2`. */
function fieldLabel(location: readonly (string | number)[]): string {
  const last = String(location[location.length - 1] ?? '');
  const list = fieldLabels[String(location[location.length - 2] ?? '')];
  if (list !== undefined && /^\d+$/.test(last)) {
    return `${list}, פריט ${Number(last) + 1}`;
  }
  return fieldLabels[last] ?? last;
}

/** One Hebrew message per 422 issue, each naming the rejected field. */
export function getFieldErrors(error: unknown): FieldError[] {
  if (!(error instanceof ApiError)) {
    return [];
  }
  return error.validationIssues.map((issue) => {
    const location = issue.loc.filter((part) => part !== 'body');
    const field = String(location[location.length - 1] ?? '');
    const label = fieldLabel(location);
    const build = issueMessages[issue.type] ?? genericFieldMessage;
    return { path: location.join('.'), field, message: build(label) };
  });
}

/** True when the server rejected the request because the experiment is read-only. */
export function isFrozenError(error: unknown): boolean {
  return error instanceof ApiError && error.code === 'EXPERIMENT_FROZEN';
}

/** The text to show for a failed request: field messages for a 422, otherwise the central one. */
export function getExperimentErrorMessage(error: unknown): string {
  const fieldErrors = getFieldErrors(error);
  if (fieldErrors.length > 0) {
    return fieldErrors.map((item) => item.message).join(' ');
  }
  return getErrorMessage(error);
}

registerErrorMessages(experimentCodeMessages);
