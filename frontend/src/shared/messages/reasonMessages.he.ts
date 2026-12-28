/**
 * Hebrew text per path reason code of the Experiments module (Spec 01, R1 to R5).
 * Shared by the path editor and the participants path choice list (Spec 02 DD-8). These are
 * texts only. Whether a path is assignable is always decided by the server.
 */
export const reasonMessages: Record<string, string> = {
  PATH_HAS_NO_ACTIVITIES: 'במסלול אין פעילויות.',
  REFERENCE_INVALID: 'הווריאנט או התנאי שנבחרו אינם שייכים לניסוי.',
  ACTIVITY_VARIANT_NOT_SELECTED: 'לא נבחר וריאנט של משימה.',
  ACTIVITY_CONDITION_NOT_SELECTED: 'לא נבחר תנאי.',
  VARIANT_CONTENT_INCOMPLETE: 'תוכן הווריאנט אינו שלם.',
};

export const unknownReasonMessage = 'המסלול אינו ניתן לשיוך מסיבה שאינה מוכרת.';

export interface ReasonIssue {
  code: string;
  position?: number | null;
}

/** One Hebrew sentence for an issue. The activity position is prefixed when the server sent it. */
export function describeIssue(issue: ReasonIssue): string {
  const text = reasonMessages[issue.code] ?? unknownReasonMessage;
  return issue.position === null || issue.position === undefined
    ? text
    : `פעילות ${issue.position}: ${text}`;
}
