// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { RouterProvider, createMemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../shared/api/index.ts';
import * as api from './api.ts';
import type { VariantOut } from './api.ts';
import { MobilePlanVariantForm } from './MobilePlanVariantForm.tsx';

vi.mock('./api.ts');

const NOW = '2026-01-01T00:00:00Z';

function variant(missing: string[]): VariantOut {
  return {
    id: 'v1',
    task_id: 't1',
    name: 'גרסה',
    instructions: '',
    scenario: '',
    content: {
      task_type: 'mobile_plan',
      schema_version: 1,
      offers: [
        {
          company: '',
          plan_name: '',
          advertised_price: '',
          data_allowance: '',
          marketing_text: '',
          tabs: { plan_details: '', domestic_browsing: '', clarifications: '', countries: [] },
        },
        {
          company: '',
          plan_name: '',
          advertised_price: '',
          data_allowance: '',
          marketing_text: '',
          tabs: { plan_details: '', domestic_browsing: '', clarifications: '', countries: [] },
        },
      ],
    },
    missing_fields: missing,
    version: 1,
    updated_at: NOW,
  };
}

function renderForm(stored: VariantOut, readOnly = false) {
  const router = createMemoryRouter([
    {
      path: '/',
      element: (
        <MobilePlanVariantForm taskId="t1" variant={stored} readOnly={readOnly} onSaved={vi.fn()} />
      ),
    },
  ]);
  render(<RouterProvider router={router} />);
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe('mobile plan variant form', () => {
  it('marks required fields from missing_fields and updates them after a save', async () => {
    renderForm(variant(['instructions', 'offers.0.company']));
    expect(screen.getAllByText('שדה חובה, עדיין חסר')).toHaveLength(2);

    vi.mocked(api.updateVariant).mockResolvedValue(variant(['scenario']));
    fireEvent.click(screen.getByRole('button', { name: 'שמירת הגרסה' }));

    await waitFor(() => expect(screen.getAllByText('שדה חובה, עדיין חסר')).toHaveLength(1));
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('shows a live count of the countries, ignoring blank lines', () => {
    renderForm(variant([]));
    const field = screen.getByLabelText('מדינות, מדינה אחת בכל שורה (הצעה 1)');
    fireEvent.change(field, { target: { value: 'צרפת\n\nספרד\n' } });
    expect(screen.getByText('מספר המדינות: 2')).toBeTruthy();
  });

  it('keeps the typed values when a save fails', async () => {
    renderForm(variant([]));
    vi.mocked(api.updateVariant).mockRejectedValue(new ApiError({ kind: 'network' }));
    const field = screen.getByLabelText('חברה (הצעה 1)') as HTMLInputElement;
    fireEvent.change(field, { target: { value: 'חברה בדויה' } });
    fireEvent.click(screen.getByRole('button', { name: 'שמירת הגרסה' }));

    await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy());
    expect((screen.getByLabelText('חברה (הצעה 1)') as HTMLInputElement).value).toBe('חברה בדויה');
  });

  it('shows each rejected value beside its own field and never hides an error', async () => {
    renderForm(variant([]));
    // The locations as the real server returns them.
    const tag = ['body', 'content', '<unknown_field>'];
    vi.mocked(api.updateVariant).mockRejectedValue(
      new ApiError({
        kind: 'http',
        status: 422,
        detail: [
          { loc: [...tag, 'offers', 1, 'company'], type: 'string_too_long' },
          { loc: [...tag, 'offers', 0, 'tabs', 'plan_details'], type: 'string_too_long' },
          { loc: [...tag, 'offers', 0, 'tabs', 'countries', 2], type: 'string_too_long' },
          { loc: [...tag, 'offers', 0, 'surprise'], type: 'extra_forbidden' },
        ],
      }),
    );
    fireEvent.click(screen.getByRole('button', { name: 'שמירת הגרסה' }));

    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('surprise'));
    const described = (label: string) => {
      const id = screen.getByLabelText(label).getAttribute('aria-describedby');
      return id ? document.getElementById(id)?.textContent : null;
    };
    expect(described('חברה (הצעה 1)')).toBeNull();
    expect(described('חברה (הצעה 2)')).toContain('ארוך מדי');
    expect(described('לשונית: פרטי החבילה (הצעה 1)')).toContain('ארוך מדי');
    expect(described('מדינות, מדינה אחת בכל שורה (הצעה 1)')).toContain('מדינות, פריט 3');
  });

  it('renders read-only without a save button on a frozen experiment', () => {
    renderForm(variant([]), true);
    expect(screen.queryByRole('button', { name: 'שמירת הגרסה' })).toBeNull();
    expect((screen.getByLabelText('חברה (הצעה 1)') as HTMLInputElement).readOnly).toBe(true);
  });
});
