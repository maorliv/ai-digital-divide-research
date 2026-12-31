// Draft wording for Hebrew review (design, "Hebrew text catalog"). No message carries an
// internal identifier or a technical detail (14.21).
export const chatMessages = {
  label: "צ'אט מדומה – תשובות סינתטיות לצורכי הדגמה",
  empty: 'אין הודעות עדיין.',
  loading: 'טוענים את השיחה…',
  historyFailed: 'לא ניתן לטעון את השיחה כרגע.',
  retry: 'נסו שוב',
  unavailable: "הצ'אט אינו זמין כרגע.",
  senderParticipant: 'את/ה',
  senderAssistant: 'עוזר מדומה',
  composerLabel: 'הודעה',
  send: 'שליחה',
  sendHint: 'Ctrl+Enter שולח את ההודעה.',
  pending: 'ממתין לתשובה…',
  blankContent: 'יש להקליד הודעה לפני השליחה.',
  tooLong: 'ההודעה ארוכה מדי. אפשר לשלוח עד 10,000 תווים.',
  sendFailed: 'השליחה נכשלה או שלא ניתן היה לאשר אותה. אפשר לנסות שוב.',
} as const;
