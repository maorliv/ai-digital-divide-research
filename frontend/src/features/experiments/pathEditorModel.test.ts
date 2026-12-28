import { describe, expect, it } from 'vitest';
import type { TaskWithVariants } from './api.ts';
import {
  addActivity,
  changeTask,
  changeVariant,
  draftFromActivities,
  moveActivity,
  removeActivity,
  toPathSave,
  variantsForTask,
} from './pathEditorModel.ts';

const tasks = [
  { id: 't1', variants: [{ id: 'v1' }, { id: 'v2' }] },
  { id: 't2', variants: [{ id: 'v3' }] },
] as TaskWithVariants[];

function rows() {
  return draftFromActivities(
    [
      { activity_id: 'a2', position: 2, task_variant_id: 'v3', condition_id: 'c1' },
      { activity_id: 'a1', position: 1, task_variant_id: 'v1', condition_id: null },
    ],
    tasks,
  );
}

describe('path editor model', () => {
  it('orders the saved activities by position and derives the task of each variant', () => {
    expect(rows().map((r) => [r.activityId, r.taskId, r.variantId])).toEqual([
      ['a1', 't1', 'v1'],
      ['a2', 't2', 'v3'],
    ]);
  });

  it('moves a row and leaves the list unchanged at either end', () => {
    const list = rows();
    expect(moveActivity(list, 0, 1).map((r) => r.activityId)).toEqual(['a2', 'a1']);
    expect(moveActivity(list, 0, -1)).toBe(list);
    expect(moveActivity(list, 1, 1)).toBe(list);
  });

  it('removes a row and appends an empty row', () => {
    const list = rows();
    expect(removeActivity(list, 0).map((r) => r.activityId)).toEqual(['a2']);
    const added = addActivity(list);
    expect(added).toHaveLength(3);
    expect(added[2]).toMatchObject({ activityId: null, taskId: null, variantId: null });
  });

  it('offers only the variants of the selected task', () => {
    expect(variantsForTask(tasks, 't1').map((v) => v.id)).toEqual(['v1', 'v2']);
    expect(variantsForTask(tasks, null)).toEqual([]);
  });

  it('clears the variant when the task changes and flags it', () => {
    const changed = changeTask(rows(), 0, 't2');
    expect(changed[0]).toMatchObject({ taskId: 't2', variantId: null, variantCleared: true });
    expect(changeVariant(changed, 0, 'v3')[0].variantCleared).toBe(false);
    const same = rows();
    expect(changeTask(same, 0, 't1')[0]).toBe(same[0]);
  });

  it('allows the same variant in several rows', () => {
    const list = changeVariant(addActivity(rows()), 2, 'v1');
    expect(list.filter((r) => r.variantId === 'v1')).toHaveLength(2);
  });

  it('sends activity_id for kept rows and null for new and unselected fields', () => {
    const list = addActivity(rows());
    expect(toPathSave('מסלול', list)).toEqual({
      name: 'מסלול',
      activities: [
        { activity_id: 'a1', task_variant_id: 'v1', condition_id: null },
        { activity_id: 'a2', task_variant_id: 'v3', condition_id: 'c1' },
        { activity_id: null, task_variant_id: null, condition_id: null },
      ],
    });
  });
});
