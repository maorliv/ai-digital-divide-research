import type { ParticipantStatus } from './api/participantsApi.ts';

/** Status text. A locked participant is never described as started or in progress (P14). */
export const statusLabels: Record<ParticipantStatus, string> = {
  unassigned: 'ללא מסלול',
  assigned: 'משויך, ניתן לשינוי',
  locked: 'נעול',
};

export const lockedRowText = 'נעול, לא ניתן לשינוי';

export const lockNote =
  'נעילה מעידה רק על כך שהשיוך אינו ניתן לשינוי. היא אינה מראה שהמשתתף התחיל את הניסוי.';
