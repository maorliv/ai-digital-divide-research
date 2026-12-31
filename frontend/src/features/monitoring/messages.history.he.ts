// Hebrew wording of the recorded conversation history. Message classes stay in `messages.he.ts`.
// Nothing here says that a message was received, displayed or read, or that a chat was or was not
// attempted (16.12, 16.4).
export const historyHeading = 'היסטוריית שיחה מתועדת';
export const historyLoadingText = 'טוען את היסטוריית השיחה…';
export const senderLabels = {
  participant: 'משתתף',
  assistant: 'עוזר (מדומה)',
} as const;
export const sequenceLabel = 'מספר סידורי';
export const createdAtLabel = 'זמן רישום';
export const recordedMessagesLabel = 'הודעות מתועדות';
export const messagesRegionLabel = 'תוכן הודעה מתועדת';
export const noOccurrencesText = 'לא נמצאו למשתתף זה פעילויות מתוכננות או מתועדות.';
export const showMoreLabel = 'הצג עוד';
export const unmatchedMessagesHeading = 'הודעות שלא הותאמו להיסטוריה';
export const unmatchedMessagesNote = 'מוצגים פרטי רישום בלבד, ללא תוכן.';
export function messageCountText(count: number): string {
  return `${count}`;
}
export function showMoreText(remaining: number): string {
  return `${showMoreLabel} (${remaining})`;
}
