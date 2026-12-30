import type { MessageClass, ParticipationState } from './api/monitoringApi.ts';

// The one catalog of Hebrew wording of this feature. A message class has one entry here and is
// rendered by `MessageText`, which exposes the class as `data-message-class`.

/** Classes the server sends, and MC-20, which the layout states by itself. */
export type CatalogClass = MessageClass | 'MC-20';

export const messageCatalog: Record<CatalogClass, string> = {
  'MC-5': 'הצ׳אט אינו זמין בגרסה זו. ההרשאה המוצגת היא גישה שהוקצתה בלבד.',
  'MC-7': 'לא ניתן לטעון את ההגשות של משתתף זה. אפשר לנסות שוב.',
  'MC-8': 'מצב לא ידוע. הראיות אינן מספיקות, סותרות או שלא נקראו.',
  'MC-9':
    'תוכנית המסלול אינה זמינה. הפעילויות שהוגשו מוצגות ללא אימות מול תוכנית, והמספר אינו מדד להתקדמות.',
  'MC-10': 'טקסט חלקי שנשמר. זו אינה הגשה והיא לא נספרה.',
  'MC-11': 'תוכן שהוקלד אצל המשתתף ולא הגיע לשרת אינו מוצג כאן.',
  'MC-12': 'נרשמה תקלה טכנית בפעילות זו.',
  'MC-13': 'העמוד לא הצליח לטעון נתונים. זו בעיית קריאה ואינה תקלה שנרשמה בפעילות המשתתף.',
  'MC-18': 'הערך המתועד אינו תקין. הערך המקורי מוצג ללא שינוי.',
  'MC-19': 'לכל הפעילויות המתוכננות יש הגשה מאושרת, ו‑Runtime לא דיווח על השלמת ההשתתפות.',
  'MC-20':
    'תצוגה זו מיועדת להדגמות סינתטיות בלבד. היא מציגה קודי כניסה ללא התחברות חוקר ואסור להשתמש בה עם משתתפים אמיתיים.',
  'MC-22': 'חלק מהנתונים שהוחזרו לא אומתו כשייכים לניסוי זה ולא נכללו. הכיסוי חלקי.',
  'MC-23':
    'קיימת הגשה שמורה שאינה תואמת לתוכנית: מסלול, הגדרה, פעילות, גרסת משימה או תנאי. היא מוצגת בנפרד ואינה נספרת כהתקדמות מתוכננת.',
  'MC-24': 'רשומה ששייכת לניסוי זה לא הותאמה למשתתף או לפעילות מתוכננת ומוצגת בנפרד.',
};

/** The same label is used by the cards, the list and the detail. */
export const stateLabels: Record<ParticipationState, string> = {
  unassigned: 'טרם הוקצה',
  not_started: 'הוקצה אך טרם התחיל',
  in_progress: 'בביצוע',
  completed: 'הושלם',
  ended_without_completion: 'הסתיים ללא השלמה',
  unknown: 'מצב לא ידוע',
};

/** Evidence codes of an unknown state. A code that is not listed is not shown. */
export const missingEvidenceLabels: Record<string, string> = {
  clean_read: 'קריאה תקינה של כל המקורות',
  participation_end_reported_by_runtime: 'דיווח Runtime על סיום ההשתתפות',
  participation_level_evidence: 'ראיה ברמת ההשתתפות',
  progress_completeness: 'ערובה שכל פעילות שהתחילה מוחזרת',
  submissions_read: 'קריאת ההגשות',
  plan: 'תוכנית המסלול',
};
export const missingEvidencePrefix = 'חסר:';

export const progressReadFailedText = 'לא ניתן לעדכן את מצב ההשתתפות. אפשר לנסות שוב.';
export const progressReadFailedReason = 'progress_read_failed';

export const pageHeading = 'מעקב אחר משתתפים';
export const rosterTableLabel = 'רשימת המשתתפים במעקב';
export const columnLabels = {
  code: 'קוד משתתף',
  path: 'מסלול',
  state: 'מצב',
  count: 'הגשות מאושרות',
  markers: 'סימונים',
} as const;

export const noPathMarker = 'ללא מסלול';
export const pathNameUnavailable = 'שם המסלול אינו זמין';

export const countDash = '—';
export const countDashLabel = 'אין ספירה: לא הוקצה מסלול';
export const countUnknownText = 'לא ידוע';
export const countUnknownLabel = 'הספירה אינה זמינה';

export function fractionText(confirmed: number, planned: number): string {
  return `${confirmed} מתוך ${planned}`;
}
export function fractionLabel(confirmed: number, planned: number): string {
  return `${fractionText(confirmed, planned)} פעילויות עם הגשה מאושרת`;
}
export function submittedWithoutPlanText(submitted: number): string {
  return `${submitted} הוגשו ללא תוכנית`;
}

export const readProblemChip = 'בעיית קריאה';
export const technicalFailureChip = 'תקלה טכנית מתועדת';

export const participantsTabLinkLabel = 'לטבלת המשתתפים של הניסוי';

export const loadingText = 'טוען את רשימת המשתתפים…';
export const emptyRosterText = 'אין משתתפים בניסוי זה';
export const retryLabel = 'נסו שוב';
