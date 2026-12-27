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
