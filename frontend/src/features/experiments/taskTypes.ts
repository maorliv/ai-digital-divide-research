/** Task types a researcher can choose at creation, with their Hebrew names. */
export const TASK_TYPE_OPTIONS = [
  { value: 'plain_text', label: 'טקסט חופשי' },
  { value: 'mobile_plan', label: 'תוכנית סלולר' },
] as const;

export function taskTypeLabel(taskType: string): string {
  return TASK_TYPE_OPTIONS.find((option) => option.value === taskType)?.label ?? taskType;
}
