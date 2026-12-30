// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { Link, RouterProvider, createMemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../../app/App.tsx';
import * as api from './api.ts';
import type { ExperimentDetail } from './api.ts';
import { experimentsRoutes } from './routes.tsx';
import { UnsavedChangesProvider } from './UnsavedChangesProvider.tsx';
import { useUnsavedChangesGuard } from './useUnsavedChangesGuard.ts';

vi.mock('./api.ts');

const NOW = '2026-01-01T00:00:00Z';
const DIALOG_TITLE = 'יש שינויים שלא נשמרו';

function task(id: string, taskType: string): ExperimentDetail['tasks'][number] {
  return {
    id,
    experiment_id: 'e1',
    name: `משימה ${id}`,
    description: 'תיאור',
    task_type: taskType,
    version: 1,
    updated_at: NOW,
    variants: [],
  };
}

function detail(
  summary = { path_count: 3, assignable_path_count: 1 },
  frozen = false,
  taskType = 'plain_text',
): ExperimentDetail {
  return {
    id: 'e1',
    name: 'ניסוי',
    frozen,
    updated_at: NOW,
    conditions: [],
    paths: [],
    summary,
    tasks: [task('t1', taskType)],
  };
}

function renderAt(tab: 'tasks' | 'paths') {
  const router = createMemoryRouter([{ path: '/researcher', children: experimentsRoutes }], {
    initialEntries: [`/researcher/experiments/e1/${tab}`],
  });
  render(<App router={router} />);
  return router;
}

beforeEach(() => {
  vi.mocked(api.readExperiment).mockReset();
});
afterEach(cleanup);

describe('persistent header', () => {
  it('shows the assignable count out of all paths from the summary', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail());
    renderAt('tasks');
    expect(await screen.findByText('1 מתוך 3 מסלולים ניתנים לשיוך')).toBeTruthy();
    expect(screen.queryByText(/ננעל לעריכה כי/)).toBeNull();
  });

  it('explains a frozen experiment', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(
      detail({ path_count: 3, assignable_path_count: 3 }, true),
    );
    renderAt('tasks');
    expect(await screen.findByText(/ננעל לעריכה כי בוצע בו שיוך ראשון/)).toBeTruthy();
  });

  it('updates the counts after a path save', async () => {
    vi.mocked(api.readExperiment)
      .mockResolvedValueOnce(detail())
      .mockResolvedValue(detail({ path_count: 3, assignable_path_count: 2 }));
    vi.mocked(api.createPath).mockResolvedValue({} as api.PathOut);
    renderAt('paths');
    expect(await screen.findByText('1 מתוך 3 מסלולים ניתנים לשיוך')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('שם המסלול החדש'), { target: { value: 'חדש' } });
    fireEvent.click(screen.getByRole('button', { name: 'יצירת מסלול' }));
    expect(await screen.findByText('2 מתוך 3 מסלולים ניתנים לשיוך')).toBeTruthy();
  });
});

describe('task type', () => {
  it('creates a task with the chosen type and shows an existing type as fixed text', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail());
    vi.mocked(api.createTask).mockResolvedValue({} as api.TaskOut);
    renderAt('tasks');
    expect(await screen.findByText('סוג המשימה: טקסט חופשי')).toBeTruthy();
    fireEvent.mouseDown(screen.getByRole('combobox', { name: 'סוג המשימה' }));
    fireEvent.click(await screen.findByRole('option', { name: 'תוכנית סלולר' }));
    const names = screen.getAllByLabelText('שם המשימה');
    fireEvent.change(names[names.length - 1], { target: { value: 'חדשה' } });
    fireEvent.click(screen.getByRole('button', { name: 'יצירת משימה' }));
    await waitFor(() =>
      expect(api.createTask).toHaveBeenCalledWith('e1', {
        name: 'חדשה',
        description: '',
        task_type: 'mobile_plan',
      }),
    );
    // Only the creation form has a type selector.
    expect(screen.getAllByRole('combobox', { name: 'סוג המשימה' })).toHaveLength(1);
  });

  it('selects the mobile-plan form by type', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(undefined, false, 'mobile_plan'));
    renderAt('tasks');
    expect(await screen.findByText('סוג המשימה: תוכנית סלולר')).toBeTruthy();
    expect(screen.getByLabelText('חברה (הצעה 1)')).toBeTruthy();
    expect(screen.queryByLabelText('חומרי מקור')).toBeNull();
  });

  it('shows an error, not a blank form, for an unknown type', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(undefined, false, 'quiz'));
    renderAt('tasks');
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('quiz');
    expect(screen.queryByLabelText('שם הגרסה')).toBeNull();
  });
});

describe('unsaved-changes guard', () => {
  async function typeTaskName(value: string) {
    const input = (await screen.findAllByLabelText('שם המשימה'))[0] as HTMLInputElement;
    fireEvent.change(input, { target: { value } });
    return input;
  }

  it('asks before leaving a dirty form and stays on the page when asked', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail());
    const router = renderAt('tasks');
    await typeTaskName('שינוי');
    fireEvent.click(screen.getByRole('tab', { name: 'מסלולים' }));
    expect(await screen.findByText(DIALOG_TITLE)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'הישארות בדף' }));
    await waitFor(() => expect(screen.queryByText(DIALOG_TITLE)).toBeNull());
    expect(router.state.location.pathname).toMatch(/\/tasks$/);
  });

  it('leaves after confirmation', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail());
    const router = renderAt('tasks');
    await typeTaskName('שינוי');
    fireEvent.click(screen.getByRole('tab', { name: 'מסלולים' }));
    fireEvent.click(await screen.findByRole('button', { name: 'יציאה ללא שמירה' }));
    await waitFor(() => expect(router.state.location.pathname).toMatch(/\/paths$/));
  });

  it('does not ask for a clean form or when the text is typed back to the saved value', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail());
    const router = renderAt('tasks');
    await typeTaskName('שינוי');
    await typeTaskName('משימה t1');
    fireEvent.click(screen.getByRole('tab', { name: 'מסלולים' }));
    await waitFor(() => expect(router.state.location.pathname).toMatch(/\/paths$/));
    expect(screen.queryByText(DIALOG_TITLE)).toBeNull();
  });

  it('does not ask after a successful save', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail());
    vi.mocked(api.updateTask).mockResolvedValue({} as api.TaskOut);
    const router = renderAt('tasks');
    await typeTaskName('שינוי');
    fireEvent.click(screen.getAllByRole('button', { name: 'שמירת המשימה' })[0]);
    await waitFor(() => expect(api.updateTask).toHaveBeenCalled());
    // The form reports clean once the save has been applied.
    await waitFor(() => {
      const probe = new Event('beforeunload', { cancelable: true });
      window.dispatchEvent(probe);
      expect(probe.defaultPrevented).toBe(false);
    });
    fireEvent.click(screen.getByRole('tab', { name: 'מסלולים' }));
    await waitFor(() => expect(router.state.location.pathname).toMatch(/\/paths$/));
    expect(screen.queryByText(DIALOG_TITLE)).toBeNull();
  });

  it('covers the path editor', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue({
      ...detail(),
      paths: [
        {
          id: 'p1',
          experiment_id: 'e1',
          name: 'מסלול',
          version: 1,
          updated_at: NOW,
          assignable: false,
          issues: [],
          activities: [],
        },
      ],
    });
    renderAt('paths');
    fireEvent.change(await screen.findByRole('textbox', { name: 'שם המסלול' }), {
      target: { value: 'שם אחר' },
    });
    fireEvent.click(screen.getByRole('tab', { name: 'משימות' }));
    expect(await screen.findByText(DIALOG_TITLE)).toBeTruthy();
  });

  it('warns on beforeunload only while a form is dirty', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail());
    renderAt('tasks');
    await screen.findAllByLabelText('שם המשימה');
    const clean = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(clean);
    expect(clean.defaultPrevented).toBe(false);
    await typeTaskName('שינוי');
    const dirty = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(dirty);
    expect(dirty.defaultPrevented).toBe(true);
  });

  it('does not block a search-param change on the same path', async () => {
    function DirtyForm() {
      useUnsavedChangesGuard(true);
      return <Link to="?q=1">סינון</Link>;
    }
    const router = createMemoryRouter([
      {
        path: '/',
        element: (
          <UnsavedChangesProvider>
            <DirtyForm />
          </UnsavedChangesProvider>
        ),
      },
    ]);
    render(<RouterProvider router={router} />);
    fireEvent.click(screen.getByRole('link', { name: 'סינון' }));
    await waitFor(() => expect(router.state.location.search).toBe('?q=1'));
    expect(screen.queryByText(DIALOG_TITLE)).toBeNull();
  });
});
