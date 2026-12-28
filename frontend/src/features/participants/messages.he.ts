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
