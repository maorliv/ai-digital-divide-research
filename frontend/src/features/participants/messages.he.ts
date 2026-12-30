import type { ParticipantStatus } from './api/participantsApi.ts';

/** Status text. A locked participant is never described as started or in progress (P14). */
export const statusLabels: Record<ParticipantStatus, string> = {
  unassigned: 'ללא מסלול',
  assigned: 'משויך, ניתן לשינוי',
  locked: 'נעול',
};

export const busyPreviewMessage =
  'לא ניתן לטעון כרגע את מצב המסלולים כי הניסוי בשימוש. יש לנסות שוב בעוד רגע.';
export const retryLabel = 'נסו שוב';
export const loadingPreviewMessage = 'טוען את המסלולים…';
export const choiceListLabel = 'בחירת מסלול';
export const currentPathLabel = 'המסלול הנוכחי';
export const noAssignablePathMessage = 'אין כרגע מסלול שניתן לשייך אליו משתתפים.';

export function choiceCountsText(participants: number, locked: number): string {
  return `${participants} משתתפים במסלול, מהם ${locked} נעולים`;
}

export const lockedRowText = 'נעול, לא ניתן לשינוי';

export const lockNote =
  'נעילה מעידה רק על כך שהשיוך אינו ניתן לשינוי. היא אינה מראה שהמשתתף התחיל את הניסוי.';

export const dialogTitleAssign = 'שיוך משתתף למסלול';
export const dialogTitleReassign = 'שינוי שיוך משתתף';
export const assignButtonLabel = 'שיוך';
export const reassignButtonLabel = 'שינוי שיוך';
export const continueLabel = 'המשך';
export const cancelLabel = 'ביטול';
export const unassignButtonLabel = 'הסרת שיוך';
export const unassignConfirmText =
  'להסיר את השיוך של המשתתף? המשתתף יישאר ללא מסלול ולא יוכל להתחיל בניסוי.';
export const unassignConfirmLabel = 'הסרת השיוך';

export const freezeWarningTitle = 'השיוך הראשון מקבע את הניסוי';
export const freezeWarningBody =
  'לאחר השיוך לא ניתן יהיה לערוך את הגדרת הניסוי ולא ניתן יהיה להוסיף לו מסלולים.';
export const freezeWarningCancelLabel = 'ביטול וחזרה לעריכה';
export const freezeWarningConfirmLabel = 'אישור ושיוך';
export const freezeWarningIssuesHeading = 'מסלולים שאינם ניתנים לשיוך כרגע:';
export const freezeWarningNoIssues = 'כל מסלולי הניסוי ניתנים לשיוך.';

export function selectedPathText(name: string): string {
  return `המסלול שנבחר: ${name}`;
}

/** Shown after an unknown outcome. The state is what was read now, not a statement of the result. */
export function observedStateText(pathName: string | null): string {
  return pathName === null
    ? 'המצב שנקרא כעת: המשתתף ללא מסלול.'
    : `המצב שנקרא כעת: המשתתף משויך למסלול ${pathName}.`;
}

export const createButtonLabel = 'יצירת משתתף';
export const creationDialogTitle = 'יצירת משתתף חדש';
export const createSubmitLabel = 'יצירה';
export const createAnotherLabel = 'יצירת משתתף נוסף';
export const closeLabel = 'סגירה';
export const clearPathLabel = 'יצירה ללא מסלול';
export const noPathChosenText = 'לא נבחר מסלול. המשתתף ייווצר ללא מסלול.';
export const retryCreationLabel = 'בדיקה וחזרה על הבקשה';
export const assignCreatedLabel = 'שיוך המשתתף';
export const creationCodeLabel = 'קוד המשתתף';
export const creationCreatedNowText = 'המשתתף נוצר עכשיו.';
export const creationAlreadyExistedText =
  'המשתתף כבר היה קיים. מוצג מצבו הנוכחי, ולא בוצע שיוך בבקשה הזו.';
export const creationUnknownText =
  'לא ניתן לדעת אם המשתתף נוצר, ולכן לא מוצג קוד. אפשר רק לבדוק ולחזור על אותה בקשה, או לסגור. הבקשה נשמרת עד שתתקבל תשובה.';
export const creationConflictText =
  'מזהה הבקשה כבר שימש בקשה אחרת, ולכן לא נשלחה בקשה נוספת ולא נוצר משתתף. יש לבדוק את הרשימה ולהתחיל יצירה חדשה.';
export function requestedPathText(name: string | null): string {
  return name === null ? 'הבקשה הוגשה ללא מסלול.' : `הבקשה הוגשה עם המסלול ${name}.`;
}
export const assignmentNoneText = 'לא התבקש שיוך.';
export const assignmentAssignedText = 'המשתתף שויך למסלול שנבחר.';
export function assignmentRefusedText(reason: string): string {
  return `המשתתף נוצר, אבל השיוך לא בוצע. ${reason}`;
}
export const assignmentUnknownText =
  'המשתתף נוצר, אבל לא ניתן לדעת אם השיוך נשמר. אפשר לבדוק את המצב ולשייך בנפרד.';
export const assignmentRefusedFallback = 'השיוך נדחה.';
export const creationSendingText = 'שולח את הבקשה…';
export const pendingRestoredNotice =
  'שליחה קודמת של יצירת משתתף לא הסתיימה. ניתן לבדוק ולחזור עם אותה בקשה.';
export const pendingDiscardedNotice =
  'נמצא רישום שמור לא תקין של שליחה קודמת, והוא הוסר. לא שוחזרה שליחה.';
export const storageUnavailableNotice =
  'אחסון הדפדפן אינו זמין, ולכן לא ניתן יהיה לשחזר שליחה שלא הסתיימה לאחר רענון הדף.';
export const copyCodeLabel = 'העתקת הקוד';
export const codeCopiedText = 'הקוד הועתק';
export const copyFallbackText =
  'לא ניתן להעתיק אוטומטית. הקוד מסומן, יש להעתיק אותו ידנית (Ctrl+C).';
export const searchLabel = 'חיפוש לפי קוד';
export const statusFilterLabel = 'סינון לפי סטטוס';
export const pathFilterLabel = 'סינון לפי מסלול';
export const allPathsOption = 'כל המסלולים';
export const noPathOption = 'ללא מסלול';
export const clearFiltersLabel = 'ניקוי הסינון';
