import type { ActivityOut, ConditionOut, PathSave, TaskWithVariants } from './api.ts';

/** One editable row. `key` identifies the row in the form only and is never sent to the server. */
export interface DraftActivity {
  key: string;
  /** Present for an activity that already exists on the server, so a save keeps its identity. */
  activityId: string | null;
  taskId: string | null;
  variantId: string | null;
  conditionId: string | null;
  /** True after a task change removed the chosen variant, so the form can say so inline. */
  variantCleared: boolean;
}

let nextKey = 0;
function newKey(): string {
  nextKey += 1;
  return `row-${nextKey}`;
}

/** Builds the form rows from the saved activities. A variant determines its task. */
export function draftFromActivities(
  activities: ActivityOut[],
  tasks: TaskWithVariants[],
): DraftActivity[] {
  return [...activities]
    .sort((a, b) => a.position - b.position)
    .map((activity) => ({
      key: newKey(),
      activityId: activity.activity_id,
      taskId:
        tasks.find((task) => task.variants.some((v) => v.id === activity.task_variant_id))?.id ??
        null,
      variantId: activity.task_variant_id,
      conditionId: activity.condition_id,
      variantCleared: false,
    }));
}

export function addActivity(rows: DraftActivity[]): DraftActivity[] {
  return [
    ...rows,
    {
      key: newKey(),
      activityId: null,
      taskId: null,
      variantId: null,
      conditionId: null,
      variantCleared: false,
    },
  ];
}

export function removeActivity(rows: DraftActivity[], index: number): DraftActivity[] {
  return rows.filter((_, i) => i !== index);
}

/** Swaps a row with its neighbour. An out-of-range move returns the rows unchanged. */
export function moveActivity(
  rows: DraftActivity[],
  index: number,
  direction: -1 | 1,
): DraftActivity[] {
  const target = index + direction;
  if (index < 0 || index >= rows.length || target < 0 || target >= rows.length) {
    return rows;
  }
  const next = [...rows];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

/** The variant is cleared whenever the task changes, because it belongs to the previous task. */
export function changeTask(rows: DraftActivity[], index: number, taskId: string | null) {
  return rows.map((row, i) =>
    i === index && row.taskId !== taskId
      ? { ...row, taskId, variantId: null, variantCleared: row.variantId !== null }
      : row,
  );
}

export function changeVariant(rows: DraftActivity[], index: number, variantId: string | null) {
  return rows.map((row, i) => (i === index ? { ...row, variantId, variantCleared: false } : row));
}

export function changeCondition(rows: DraftActivity[], index: number, conditionId: string | null) {
  return rows.map((row, i) => (i === index ? { ...row, conditionId } : row));
}

/** Variants offered for a row: only those of its selected task. */
export function variantsForTask(tasks: TaskWithVariants[], taskId: string | null) {
  return tasks.find((task) => task.id === taskId)?.variants ?? [];
}

/** The experiment's conditions with and without AI access, for the two-way toggle. */
export function toggleConditions(conditions: ConditionOut[]) {
  return {
    ai: conditions.find((c) => c.ai_access_allowed) ?? null,
    noAi: conditions.find((c) => !c.ai_access_allowed) ?? null,
  };
}

/** Request body. Kept activities send their `activity_id`; unselected fields are sent as null. */
export function toPathSave(name: string, rows: DraftActivity[]): PathSave {
  return {
    name,
    activities: rows.map((row) => ({
      activity_id: row.activityId,
      task_variant_id: row.variantId,
      condition_id: row.conditionId,
    })),
  };
}

/** Serialized form of the draft, used to tell whether it differs from the last saved path. */
export function draftSignature(name: string, rows: DraftActivity[]): string {
  return JSON.stringify(toPathSave(name, rows));
}

/** Issues the server reported for one saved activity. Rows are matched by id, not by draft position. */
export function issuesForActivity<T extends { activity_id?: string | null }>(
  issues: T[],
  activityId: string | null,
): T[] {
  return activityId === null ? [] : issues.filter((issue) => issue.activity_id === activityId);
}
