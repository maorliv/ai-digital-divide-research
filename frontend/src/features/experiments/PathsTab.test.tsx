// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../../app/App.tsx';
import { ApiError } from '../../shared/api/index.ts';
import * as api from './api.ts';
import { reasonMessages } from '../../shared/messages/reasonMessages.he.ts';
import type { ExperimentDetail } from './api.ts';
import { experimentsRoutes } from './routes.tsx';

vi.mock('./api.ts');

const NOW = '2026-01-01T00:00:00Z';

function variant(id: string, taskId: string, name: string) {
  return {
    id,
    task_id: taskId,
    name,
    instructions: 'x',
    scenario: 'x',
    content: {
      task_type: 'plain_text' as const,
      schema_version: 1 as const,
      source_materials: null,
    },
    missing_fields: [],
    version: 1,
    updated_at: NOW,
  };
}

function task(id: string, name: string, variants: ReturnType<typeof variant>[]) {
  return {
    id,
    experiment_id: 'e1',
    name,
    description: '',
    task_type: 'plain_text' as const,
    version: 1,
    updated_at: NOW,
    variants,
  };
}

function detail(frozen: boolean): ExperimentDetail {
  return {
    id: 'e1',
    name: 'ניסוי',
    frozen,
    updated_at: NOW,
    conditions: [
      { id: 'c-no', key: 'no_ai', display_name: 'ללא בינה מלאכותית', ai_access_allowed: false },
      { id: 'c-ai', key: 'ai', display_name: 'עם בינה מלאכותית', ai_access_allowed: true },
    ],
    tasks: [
      task('t1', 'משימה א', [variant('v1', 't1', 'גרסה א1'), variant('v2', 't1', 'גרסה א2')]),
      task('t2', 'משימה ב', [variant('v3', 't2', 'גרסה ב1')]),
    ],
    paths: [
      {
        id: 'p1',
        experiment_id: 'e1',
        name: 'מסלול ראשון',
        version: 1,
        updated_at: NOW,
        assignable: true,
        issues: [],
        activities: [
          { activity_id: 'a1', position: 1, task_variant_id: 'v1', condition_id: 'c-no' },
          { activity_id: 'a2', position: 2, task_variant_id: 'v3', condition_id: 'c-ai' },
        ],
      },
    ],
    summary: { path_count: 0, assignable_path_count: 0 },
  };
}

function renderPaths() {
  const router = createMemoryRouter([{ path: '/researcher', children: experimentsRoutes }], {
    initialEntries: ['/researcher/experiments/e1/paths'],
  });
  render(<App router={router} />);
}

beforeEach(() => {
  vi.mocked(api.readExperiment).mockReset();
  vi.mocked(api.savePath).mockReset();
});
afterEach(cleanup);

describe('path editor', () => {
  it('moves a row by keyboard, keeps focus on the moved row button and announces the position', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    renderPaths();
    const down = await screen.findByRole('button', { name: 'העברת פעילות 1 למטה' });
    down.focus();
    fireEvent.click(down);
    // The moved row is now second: its down button is disabled, so focus goes to its up button.
    const movedUp = await screen.findByRole('button', { name: 'העברת פעילות 2 למעלה' });
    await waitFor(() => expect(document.activeElement).toBe(movedUp));
    expect(screen.getByText('פעילות הועברה למקום 2 מתוך 2.')).toBeTruthy();
  });

  it('clears the variant and says so when the task changes', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    renderPaths();
    fireEvent.mouseDown(await screen.findByRole('combobox', { name: 'משימה בפעילות 1' }));
    fireEvent.click(await screen.findByRole('option', { name: 'משימה ב' }));
    expect(screen.getByText('המשימה שונתה ולכן הגרסה נוקתה. יש לבחור גרסה מחדש.')).toBeTruthy();
  });

  it('sends activity_id of kept rows and keeps the form when the save fails', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    vi.mocked(api.savePath).mockRejectedValue(
      new ApiError({ kind: 'http', status: 500, detail: null }),
    );
    renderPaths();
    fireEvent.click(await screen.findByRole('button', { name: 'הסרת פעילות 2' }));
    fireEvent.click(screen.getByRole('button', { name: 'שמירת המסלול' }));
    await waitFor(() => expect(api.savePath).toHaveBeenCalled());
    expect(api.savePath).toHaveBeenCalledWith('p1', {
      name: 'מסלול ראשון',
      activities: [{ activity_id: 'a1', task_variant_id: 'v1', condition_id: 'c-no' }],
    });
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'הסרת פעילות 2' })).toBeNull();
    expect(screen.getByRole('button', { name: 'הסרת פעילות 1' })).toBeTruthy();
  });

  it('shows the editor read-only for a frozen experiment', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(true));
    renderPaths();
    expect(await screen.findByRole('combobox', { name: 'משימה בפעילות 1' })).toBeTruthy();
    for (const name of ['שמירת המסלול', 'הוספת פעילות', 'העברת פעילות 1 למטה', 'הסרת פעילות 1']) {
      expect(screen.queryByRole('button', { name })).toBeNull();
    }
  });

  it('shows a row issue beside its activity after a move, matched by activity_id', async () => {
    const experiment = detail(false);
    experiment.paths[0].issues = [
      { code: 'ACTIVITY_CONDITION_NOT_SELECTED', activity_id: 'a2', position: 2 },
    ];
    vi.mocked(api.readExperiment).mockResolvedValue(experiment);
    renderPaths();
    expect(await screen.findByRole('list', { name: 'בעיות בפעילות 2' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'העברת פעילות 2 למעלה' }));
    // The activity with the issue is now first, and the issue moved with it.
    const list = await screen.findByRole('list', { name: 'בעיות בפעילות 1' });
    expect(list.textContent).toContain(reasonMessages.ACTIVITY_CONDITION_NOT_SELECTED);
    expect(screen.queryByRole('list', { name: 'בעיות בפעילות 2' })).toBeNull();
  });

  it('shows a Hebrew error and keeps the form when the server rejects an activity', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    vi.mocked(api.savePath).mockRejectedValue(
      new ApiError({
        kind: 'http',
        status: 422,
        detail: [
          { loc: ['body', 'activities', 0, 'activity_id'], msg: 'x', type: 'unknown_activity_id' },
        ],
      }),
    );
    renderPaths();
    fireEvent.click(await screen.findByRole('button', { name: 'הסרת פעילות 2' }));
    fireEvent.click(screen.getByRole('button', { name: 'שמירת המסלול' }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('נדחתה');
    expect(screen.queryByRole('button', { name: 'הסרת פעילות 2' })).toBeNull();
  });

  it('blocks every edit while a save is in flight', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    vi.mocked(api.savePath).mockReturnValue(new Promise(() => undefined));
    renderPaths();
    fireEvent.click(await screen.findByRole('button', { name: 'שמירת המסלול' }));
    await waitFor(() => {
      expect(
        (screen.getByRole('button', { name: 'הוספת פעילות' }) as HTMLButtonElement).disabled,
      ).toBe(true);
    });
    for (const name of ['הסרת פעילות 1', 'העברת פעילות 1 למטה']) {
      expect((screen.getByRole('button', { name }) as HTMLButtonElement).disabled).toBe(true);
    }
    expect(
      screen.getByRole('combobox', { name: 'משימה בפעילות 1' }).getAttribute('aria-readonly'),
    ).toBe('true');
    expect((screen.getByRole('textbox', { name: 'שם המסלול' }) as HTMLInputElement).readOnly).toBe(
      true,
    );
  });

  it('blocks a second save until the reload after a save has finished', async () => {
    vi.mocked(api.readExperiment)
      .mockResolvedValueOnce(detail(false))
      .mockReturnValue(new Promise(() => undefined));
    vi.mocked(api.savePath).mockResolvedValue({ ...detail(false).paths[0], version: 2 });
    renderPaths();
    const button = await screen.findByRole('button', { name: 'שמירת המסלול' });
    fireEvent.click(button);
    // The second read is the reload. It never answers here, so the save itself is already done.
    await waitFor(() => {
      expect(api.readExperiment).toHaveBeenCalledTimes(2);
    });
    expect((button as HTMLButtonElement).disabled).toBe(true);
    fireEvent.submit(button.closest('form') as HTMLFormElement);
    expect(api.savePath).toHaveBeenCalledTimes(1);
  });

  it('returns focus to the save button when the saved form is replaced', async () => {
    const saved = detail(false);
    saved.paths[0].version = 2;
    vi.mocked(api.readExperiment).mockResolvedValueOnce(detail(false)).mockResolvedValue(saved);
    vi.mocked(api.savePath).mockResolvedValue(saved.paths[0]);
    renderPaths();
    const before = await screen.findByRole('button', { name: 'שמירת המסלול' });
    before.focus();
    fireEvent.click(before);
    await waitFor(() => {
      const after = screen.getByRole('button', { name: 'שמירת המסלול' });
      expect(after).not.toBe(before);
      expect(document.activeElement).toBe(after);
    });
  });

  it('keeps the live region visually hidden inside a positioned parent', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    renderPaths();
    fireEvent.click(await screen.findByRole('button', { name: 'העברת פעילות 1 למטה' }));
    const region = await screen.findByText('פעילות הועברה למקום 2 מתוך 2.');
    const style = getComputedStyle(region);
    expect(style.position).toBe('absolute');
    expect(style.left).not.toBe('-9999px');
    expect(style.width).toBe('1px');
    expect(getComputedStyle(region.parentElement as HTMLElement).position).toBe('relative');
  });

  it('moves focus to a neighbor after removal, and to the add button when no row is left', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    renderPaths();
    fireEvent.click(await screen.findByRole('button', { name: 'הסרת פעילות 1' }));
    // The former second row is now first and takes the focus.
    const remaining = await screen.findByRole('button', { name: 'הסרת פעילות 1' });
    await waitFor(() => expect(document.activeElement).toBe(remaining));
    fireEvent.click(remaining);
    const add = await screen.findByRole('button', { name: 'הוספת פעילות' });
    await waitFor(() => expect(document.activeElement).toBe(add));
  });
});
