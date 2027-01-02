// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import type { ActivityPayload } from './api/runtimeApi.ts';
import { ActivityPage } from './ActivityPage.tsx';
import { EMPTY_TAB_TEXT } from './PlanCatalogView.tsx';

const TAB_LABELS = ['פרטי החבילה', 'גלישה בארץ', 'הבהרות', 'מדינות'];

function payload(activityId = 'a1', aiAccessAllowed = false): ActivityPayload {
  return {
    activity_id: activityId,
    position: 1,
    total: 2,
    instructions: 'הוראות',
    scenario: null,
    ai_access_allowed: aiAccessAllowed,
    content: {
      task_type: 'mobile_plan',
      schema_version: 1,
      offers: [
        {
          company: 'חברת ב',
          plan_name: 'חבילה שנייה',
          advertised_price: '50',
          data_allowance: '100GB',
          marketing_text: 'שיווק ב',
          tabs: {
            plan_details: 'פירוט ב',
            domestic_browsing: '',
            clarifications: 'הבהרה',
            countries: [],
          },
        },
        {
          company: 'חברת א',
          plan_name: 'חבילה ראשונה',
          advertised_price: '30',
          data_allowance: '50GB',
          marketing_text: 'שיווק א',
          tabs: {
            plan_details: 'פירוט א',
            domestic_browsing: 'גלישה',
            clarifications: 'הבהרה',
            countries: ['איטליה', 'צרפת'],
          },
        },
      ],
    },
  } as unknown as ActivityPayload;
}

function renderActivity(activity: ActivityPayload) {
  const view = (a: ActivityPayload) => (
    <AppThemeProvider>
      <ActivityPage
        activity={a}
        activityState="in_progress"
        onConfirmed={() => undefined}
        onSuperseded={() => undefined}
        onReload={() => undefined}
      />
    </AppThemeProvider>
  );
  const result = render(view(activity));
  return { ...result, rerenderWith: (a: ActivityPayload) => result.rerender(view(a)) };
}

afterEach(cleanup);

describe('PlanCatalogView', () => {
  it('shows two cards in stored order with one non-purchase button each', () => {
    renderActivity(payload());
    const cards = screen.getAllByRole('region');
    expect(cards).toHaveLength(2);
    expect(within(cards[0]).getByText('חבילה שנייה')).toBeTruthy();
    expect(within(cards[1]).getByText('חבילה ראשונה')).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'פרטים נוספים' })).toHaveLength(2);
  });

  it('shows four tabs in the fixed order with fixed labels and no search control', () => {
    renderActivity(payload());
    fireEvent.click(screen.getAllByRole('button', { name: 'פרטים נוספים' })[1]);
    const dialog = screen.getByRole('dialog', { name: 'חבילה ראשונה' });
    const tabs = within(dialog).getAllByRole('tab');
    expect(tabs.map((tab) => tab.textContent)).toEqual(TAB_LABELS);
    fireEvent.click(tabs[3]);
    expect(within(dialog).getByText('איטליה')).toBeTruthy();
    expect(within(dialog).queryByRole('searchbox')).toBeNull();
    expect(within(dialog).queryByRole('textbox')).toBeNull();
  });

  it('shows the neutral line for an empty tab', () => {
    renderActivity(payload());
    fireEvent.click(screen.getAllByRole('button', { name: 'פרטים נוספים' })[0]);
    const dialog = screen.getByRole('dialog', { name: 'חבילה שנייה' });
    fireEvent.click(within(dialog).getByRole('tab', { name: 'גלישה בארץ' }));
    expect(within(dialog).getByText(EMPTY_TAB_TEXT)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole('tab', { name: 'מדינות' }));
    expect(within(dialog).getByText(EMPTY_TAB_TEXT)).toBeTruthy();
  });

  it('renders the same content with and without AI access', () => {
    const without = renderActivity(payload('a1', false));
    const cardsWithout = screen.getAllByRole('region').map((card) => card.textContent);
    without.unmount();
    renderActivity(payload('a1', true));
    // With AI access the chat panel appends exactly one region after the offer cards.
    const regionsWith = screen.getAllByRole('region').map((card) => card.textContent);
    expect(regionsWith).toHaveLength(cardsWithout.length + 1);
    const cardsWith = regionsWith.slice(0, cardsWithout.length);
    expect(cardsWith).toEqual(cardsWithout);
  });

  it('discards dialog state when the activity changes', () => {
    const view = renderActivity(payload('a1'));
    fireEvent.click(screen.getAllByRole('button', { name: 'פרטים נוספים' })[0]);
    expect(screen.getByRole('dialog')).toBeTruthy();
    view.rerenderWith(payload('a2'));
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});
