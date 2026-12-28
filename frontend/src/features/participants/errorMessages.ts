import { ApiError, registerErrorMessages } from '../../shared/api/index.ts';

/** Hebrew message per `detail.code` of the participants routes (errors.py of the module). */
export const participantCodeMessages: Record<string, string> = {
  PARTICIPANT_NOT_FOUND: 'המשתתף המבוקש לא נמצא.',
  ASSIGNMENT_LOCKED: 'השיוך נעול ולא ניתן לשינוי. המסך עודכן.',
  ASSIGNMENT_CHANGED: 'השיוך של המשתתף השתנה בינתיים. המסך עודכן, ויש לבדוק ולנסות שוב.',
  ASSIGNMENT_NOT_SAVED: 'השיוך לא נשמר. לא נכתב דבר, ויש לנסות שוב.',
  ASSIGNMENT_NOT_CONFIRMED:
    'לא ניתן לאשר אם השיוך נשמר. יש לרענן את המסך ולבדוק את המצב לפני ניסיון חוזר.',
  PATH_NOT_ASSIGNABLE: 'מסלול הביצוע אינו ניתן לשיוך כרגע.',
  PATH_NOT_IN_EXPERIMENT: 'מסלול הביצוע אינו שייך לניסוי זה.',
  CONFIRMATION_REQUIRED: 'שינוי השיוך דורש אישור מפורש.',
  CONFIRMATION_STALE: 'מצב השיוך השתנה מאז שהאישור התבקש. המסך עודכן, ויש לאשר מחדש.',
  CREATION_NOT_SAVED: 'המשתתף לא נוצר. אפשר לחזור על אותה בקשה.',
  CREATION_NOT_CONFIRMED: 'לא ניתן לאשר אם המשתתף נוצר. אפשר לבדוק ולחזור על אותה בקשה.',
  REQUEST_ID_MISMATCH: 'מזהה הבקשה כבר שימש בקשה אחרת. לא נשלחה בקשה נוספת ולא נוצר משתתף.',
};

/** Codes that show the displayed roster is out of date, so the screen must reload. */
const staleStateCodes = new Set([
  'ASSIGNMENT_LOCKED',
  'ASSIGNMENT_CHANGED',
  'ASSIGNMENT_NOT_CONFIRMED',
  'CONFIRMATION_STALE',
  'PATH_NOT_ASSIGNABLE',
]);

/** True when a failure shows that the state on screen differs from the server's. */
export function revealsChangedState(error: unknown): boolean {
  return error instanceof ApiError && error.code !== null && staleStateCodes.has(error.code);
}

registerErrorMessages(participantCodeMessages);
