// Hebrew wording of the participant detail page. Message classes stay in `messages.he.ts` and are
// rendered by `MessageText`. Everything here is a label or a statement of one stored fact.

export const detailHeading = 'פרטי משתתף';
export const detailBackLabel = 'חזרה לרשימה';
export const detailLoadingText = 'טוען את פרטי המשתתף…';
export const participantNotFoundText = 'המשתתף לא נמצא בניסוי זה';
export const participantUnreadableText = 'קוד המשתתף ומצבו לא נקראו.';

export const planFromAssignmentText = 'התוכנית נקראה לפי הגרסה שהוקצתה';
export const planFromRuntimeText = 'התוכנית נקראה לפי הגרסה שנרשמה בהרצה';
export const definitionRefLabel = 'הגדרה';

export const activitiesHeading = 'פעילויות מתוכננות';
export const activityListLabel = 'רשימת הפעילויות לפי סדר התוכנית';
export const noActivitiesText = 'אין פעילויות מתוכננות להצגה.';
export const activitiesUnreadableText = 'רשימת הפעילויות לא נקראה.';
export function activityTitle(position: number | null | undefined, name: string | null): string {
  const ordinal = position === null || position === undefined ? null : `${position}`;
  if (ordinal && name) {
    return `${ordinal}. ${name}`;
  }
  return ordinal ?? name ?? 'פעילות ללא מיקום בתוכנית';
}

/** One label per occurrence status (10.1). A future occurrence is not described as started. */
export const occurrenceStatusLabels = {
  not_started: 'טרם התחילה',
  start_not_established: 'לא נקבע אם התחילה',
  in_progress: 'בביצוע',
  completed: 'הושלמה',
  timed_out: 'הסתיימה בחריגת זמן',
  incomplete: 'הסתיימה ללא השלמה',
  technical_failure: 'תקלה טכנית',
  conflicting: 'הראיות סותרות',
} as const;
export const occurrenceStatusPrefix = 'מצב הפעילות:';

export const plannedHeading = 'תצורה מתוכננת';
export const experiencedHeading = 'תצורה שנחוותה';
export const plannedUnavailableText = 'התוכנית אינה זמינה, ולכן אין תצורה מתוכננת להצגה.';
export const experiencedNoneText = 'לא נרשמה תצורה שנחוותה.';
export const experiencedUnreadText = 'התצורה שנחוותה לא נקראה בגלל בעיית קריאה.';
export const configLabels = {
  task: 'משימה',
  variant: 'גרסת משימה',
  condition: 'תנאי',
  definition: 'הגדרה',
} as const;
export const nameUnavailableText = 'השם אינו זמין';
export const notRecordedConfigText = 'לא נרשם';

export const permissionLabel = 'הרשאת AI שהוקצתה';
export const permissionValues = {
  allowed: 'מותר',
  not_allowed: 'אסור',
  unavailable: 'לא זמין',
} as const;
export const permissionNotEstablishedText = 'ההרשאה לפי התנאי שנחווה לא נקבעה.';

export const timingHeading = 'מדידת זמן';
export const timingStatusTexts = {
  yet_to_start: 'המדידה טרם החלה',
  measurement_in_progress: 'מדידה מתנהלת. אין שעון חי',
  start_not_established: 'המדידה אינה זמינה: לא נקבע אם הפעילות התחילה',
  read_failed: 'הערך לא נטען בגלל בעיית קריאה',
  unavailable_without_cause: 'לא זמין, ללא סיבה מתועדת',
} as const;
export function unavailableCauseText(cause: string): string {
  return `לא זמין. סיבה: ${cause}`;
}
export const timingFieldLabels = {
  started_at: 'התחלה',
  ended_at: 'סיום',
  submitted_at: 'זמן הגשה',
  duration_ms: 'משך',
} as const;
export const timingSourceLabel = 'פעולת Runtime';
export const invalidValueMarker = 'ערך לא תקין';
export const durationsDifferText = 'ערכי המשך שונים בין שתי הפעולות. שני הערכים מוצגים.';
export const millisecondsUnit = 'מילישניות';
export const zeroMeasuredText = '0 מילישניות, נמדד';
export const utcLabel = 'UTC';

export const outputHeading = 'פלט';
export const confirmedSubmissionLabel = 'הגשה מאושרת';
export const submissionIdLabel = 'מזהה הגשה';
export const submittedAtLabel = 'זמן הגשה';
export const repeatedSubmissionText = 'הגשה חוזרת: כפילות של הגשה אחרת';
export const noOutputText = 'לא תועד פלט';
export const noConfirmedSubmissionText = 'לא תועדה הגשה מאושרת';
export const outputRegionLabel = 'תוכן הפלט כטקסט פשוט';
export const partialOutputRegionLabel = 'תוכן הטקסט החלקי כטקסט פשוט';

export const unplannedHeading = 'הוגשו ללא תוכנית';
export const mismatchedHeading = 'הגשות שאינן תואמות לתוכנית';
export const inputUnavailableSuffix = 'לא זמין';
