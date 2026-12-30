// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { ApiError } from '../../shared/api/index.ts';
import * as api from './api.ts';
import type { ExperimentDetail } from './api.ts';
import { experimentCodeMessages } from './errorMessages.ts';
import { PlainText } from './PlainText.tsx';
import { experimentsRoutes } from './routes.tsx';

vi.mock('./api.ts');

const NOW = '2026-01-01T00:00:00Z';

function detail(frozen: boolean): ExperimentDetail {
  return {
    id: 'e1',
    name: 'ניסוי לדוגמה',
    frozen,
    updated_at: NOW,
    conditions: [],
    paths: [],
    summary: { path_count: 0, assignable_path_count: 0 },
    tasks: [
      {
        id: 't1',
        experiment_id: 'e1',
        name: 'משימה א',
        description: 'תיאור שמור',
        task_type: 'plain_text',
        version: 1,
        updated_at: NOW,
        variants: [
          {
            id: 'v1',
            task_id: 't1',
            name: 'גרסה 1',
            instructions: 'הוראות',
            scenario: 'תרחיש',
            content: { task_type: 'plain_text', schema_version: 1, source_materials: null },
            missing_fields: [],
            version: 1,
            updated_at: NOW,
          },
        ],
      },
    ],
  };
}

function renderTasksTab() {
  const router = createMemoryRouter([{ path: '/researcher', children: experimentsRoutes }], {
    initialEntries: ['/researcher/experiments/e1/tasks'],
  });
  render(<App router={router} />);
}

beforeEach(() => {
  vi.mocked(api.readExperiment).mockReset();
});
afterEach(cleanup);

describe('tasks tab', () => {
  it('keeps the entered values and shows the Hebrew field message when a save is rejected', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(false));
    vi.mocked(api.updateTask).mockRejectedValue(
      new ApiError({
        kind: 'http',
        status: 422,
        detail: [{ loc: ['body', 'name'], msg: 'blank', type: 'blank_name' }],
      }),
    );
    renderTasksTab();

    const nameField = (await screen.findAllByLabelText('שם המשימה'))[0] as HTMLInputElement;
    fireEvent.change(nameField, { target: { value: 'שם שהוזן' } });
    fireEvent.click(screen.getAllByRole('button', { name: 'שמירת המשימה' })[0]);

    expect(await screen.findByText('השדה "שם" אינו יכול להיות ריק.')).toBeTruthy();
    expect(nameField.value).toBe('שם שהוזן');
  });

  it('turns the editors read-only on a frozen revalidation without clearing unsaved text', async () => {
    vi.mocked(api.readExperiment)
      .mockResolvedValueOnce(detail(false))
      .mockResolvedValue(detail(true));
    vi.mocked(api.updateVariant).mockResolvedValue({} as api.VariantOut);
    renderTasksTab();

    const description = (await screen.findAllByLabelText('תיאור'))[0] as HTMLTextAreaElement;
    fireEvent.change(description, { target: { value: 'טקסט שלא נשמר' } });
    // The last task name and variant name fields belong to the two creation forms.
    const newTaskName = screen.getAllByLabelText('שם המשימה').at(-1) as HTMLInputElement;
    fireEvent.change(newTaskName, { target: { value: 'משימה שלא נשמרה' } });
    const newVariantName = screen.getAllByLabelText('שם הגרסה').at(-1) as HTMLInputElement;
    fireEvent.change(newVariantName, { target: { value: 'גרסה שלא נשמרה' } });
    expect(screen.getByText('ניתן לעריכה')).toBeTruthy();

    // Saving another form revalidates the shell, which now reports a frozen experiment.
    fireEvent.click(screen.getByRole('button', { name: 'שמירת הגרסה' }));

    expect(await screen.findByText('נעול לעריכה (קריאה בלבד)')).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole('button', { name: 'שמירת הגרסה' })).toBeNull());
    for (const name of ['שמירת המשימה', 'יצירת משימה', 'הוספת גרסה']) {
      expect(screen.queryByRole('button', { name })).toBeNull();
    }
    expect(description.readOnly).toBe(true);
    expect(description.value).toBe('טקסט שלא נשמר');
    expect(newTaskName.isConnected).toBe(true);
    expect(newTaskName.readOnly).toBe(true);
    expect(newTaskName.value).toBe('משימה שלא נשמרה');
    expect(newVariantName.isConnected).toBe(true);
    expect(newVariantName.readOnly).toBe(true);
    expect(newVariantName.value).toBe('גרסה שלא נשמרה');
    expect(screen.getByText('משימה חדשה')).toBeTruthy();
    expect(screen.getByText('גרסה חדשה')).toBeTruthy();
  });

  it('shows no empty creation forms for an already frozen experiment', async () => {
    vi.mocked(api.readExperiment).mockResolvedValue(detail(true));
    renderTasksTab();

    expect(await screen.findByText('נעול לעריכה (קריאה בלבד)')).toBeTruthy();
    expect(screen.getAllByLabelText('שם המשימה')).toHaveLength(1);
    expect(screen.getAllByLabelText('שם הגרסה')).toHaveLength(1);
    expect(screen.queryByText('משימה חדשה')).toBeNull();
    expect(screen.queryByText('גרסה חדשה')).toBeNull();
    for (const name of ['שמירת המשימה', 'יצירת משימה', 'שמירת הגרסה', 'הוספת גרסה']) {
      expect(screen.queryByRole('button', { name })).toBeNull();
    }
  });

  it('turns the screen read-only on EXPERIMENT_FROZEN, keeping the text and the message', async () => {
    vi.mocked(api.readExperiment)
      .mockResolvedValueOnce(detail(false))
      .mockResolvedValue(detail(true));
    vi.mocked(api.createTask).mockRejectedValue(
      new ApiError({ kind: 'http', status: 409, detail: { code: 'EXPERIMENT_FROZEN' } }),
    );
    renderTasksTab();

    const newTaskName = (await screen.findAllByLabelText('שם המשימה')).at(-1) as HTMLInputElement;
    fireEvent.change(newTaskName, { target: { value: 'משימה שנדחתה' } });
    fireEvent.click(screen.getByRole('button', { name: 'יצירת משימה' }));

    expect(await screen.findByText('נעול לעריכה (קריאה בלבד)')).toBeTruthy();
    expect(screen.getByText(experimentCodeMessages.EXPERIMENT_FROZEN)).toBeTruthy();
    expect(api.readExperiment).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole('button', { name: 'יצירת משימה' })).toBeNull();
    expect(newTaskName.readOnly).toBe(true);
    expect(newTaskName.value).toBe('משימה שנדחתה');
  });
});

describe('PlainText', () => {
  it('renders line breaks and mixed Hebrew and Latin text as text, not markup', () => {
    const value = 'שלום hello\n<b>לא מודגש</b>';
    const { container } = render(<PlainText value={value} />);
    const element = container.firstElementChild as HTMLElement;
    expect(element.textContent).toBe(value);
    expect(element.querySelector('b')).toBeNull();
    expect(element.getAttribute('dir')).toBe('auto');
    expect(getComputedStyle(element).whiteSpace).toBe('pre-wrap');
  });
});
