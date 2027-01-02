// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import type { ActivityPayload } from './api/runtimeApi.ts';
import { ActivityPage } from './ActivityPage.tsx';

const OPEN = 'פרטים נוספים';
const TAB_LABELS = ['פרטי החבילה', 'גלישה בארץ', 'הבהרות', 'מדינות'];

function offer(name: string) {
  return {
    company: 'חברה',
    plan_name: name,
    advertised_price: '30',
    data_allowance: '50GB',
    marketing_text: 'שיווק',
    tabs: {
      plan_details: 'פירוט',
      domestic_browsing: 'גלישה',
      clarifications: 'הבהרה',
      countries: ['איטליה'],
    },
  };
}

function payload(content: unknown): ActivityPayload {
  return {
    activity_id: 'a1',
    position: 1,
    total: 1,
    instructions: 'הוראות',
    scenario: null,
    ai_access_allowed: false,
    content,
  } as unknown as ActivityPayload;
}

const valid = { task_type: 'mobile_plan', schema_version: 1, offers: [offer('א'), offer('ב')] };

function renderActivity(activity: ActivityPayload) {
  return render(
    <AppThemeProvider>
      <ActivityPage
        activity={activity}
        activityState="in_progress"
        onConfirmed={() => undefined}
        onSuperseded={() => undefined}
      />
    </AppThemeProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('PlanCatalogView local state and accessibility', () => {
  it('sends no request and writes no storage when a dialog opens or a tab changes', () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    renderActivity(payload(valid));
    fireEvent.click(screen.getAllByRole('button', { name: OPEN })[0]);
    const dialog = screen.getByRole('dialog', { name: 'א' });
    fireEvent.click(within(dialog).getByRole('tab', { name: TAB_LABELS[2] }));
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(setItem).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it('is modal, moves focus in, closes on Escape and returns focus to the opener', () => {
    renderActivity(payload(valid));
    const opener = screen.getAllByRole('button', { name: OPEN })[1];
    opener.focus();
    fireEvent.click(opener);
    const dialog = screen.getByRole('dialog', { name: 'ב' });
    expect(dialog.getAttribute('aria-modal')).toBe('true');
    expect(dialog.contains(document.activeElement)).toBe(true);
    fireEvent.keyDown(dialog, { key: 'Escape' });
    return vi.waitFor(() => {
      expect(screen.queryByRole('dialog')).toBeNull();
      expect(document.activeElement).toBe(opener);
    });
  });

  it('moves between tabs with arrow keys in right-to-left order', () => {
    renderActivity(payload(valid));
    fireEvent.click(screen.getAllByRole('button', { name: OPEN })[0]);
    const dialog = screen.getByRole('dialog');
    const tabs = within(dialog).getAllByRole('tab');
    tabs[0].focus();
    // In right-to-left the first tab is on the right, so ArrowLeft moves to the next tab.
    fireEvent.keyDown(tabs[0], { key: 'ArrowLeft' });
    expect(document.activeElement).toBe(tabs[1]);
    fireEvent.keyDown(tabs[1], { key: 'ArrowRight' });
    expect(document.activeElement).toBe(tabs[0]);
  });

  it('keeps the content selectable and intercepts no copy event', () => {
    renderActivity(payload(valid));
    const card = screen.getAllByRole('region')[0];
    expect(getComputedStyle(card).userSelect).not.toBe('none');
    const copy = new Event('copy', { bubbles: true, cancelable: true });
    card.dispatchEvent(copy);
    expect(copy.defaultPrevented).toBe(false);
  });

  it('shows content-unavailable and no view for a malformed or unsupported type', () => {
    for (const content of [
      { task_type: 'unknown', schema_version: 1 },
      { task_type: 'mobile_plan', schema_version: 2, offers: [] },
    ]) {
      const view = renderActivity(payload(content));
      expect(screen.queryAllByRole('region')).toHaveLength(0);
      expect(screen.getByRole('alert')).toBeTruthy();
      view.unmount();
    }
  });

  it('contains a render failure, sends nothing and retry renders again', () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    const broken = { task_type: 'mobile_plan', schema_version: 1 };
    renderActivity(payload(broken));
    expect(screen.getByRole('alert')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'ניסיון חוזר' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'ניסיון חוזר' }));
    expect(screen.getByRole('button', { name: 'ניסיון חוזר' })).toBeTruthy();
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0);
  });
});
