// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as api from './api/participantsApi.ts';
import type { ParticipantOverview } from './api/participantsApi.ts';
import {
  clearFiltersLabel,
  codeCopiedText,
  copyFallbackText,
  createButtonLabel,
  pathFilterLabel,
  searchLabel,
} from './messages.he.ts';
import { ParticipantsTab } from './ParticipantsTab.tsx';
import tabSource from './ParticipantsTab.tsx?raw';
import { keepRosterOnFilterChange } from './useRosterFilters.ts';
import filtersSource from './useRosterFilters.ts?raw';

vi.mock('./api/participantsApi.ts');

function row(code: string, status: 'unassigned' | 'assigned' | 'locked', pathId: string | null) {
  return {
    participant_id: `id-${code}`,
    code,
    status,
    assigned_path_id: pathId,
    created_at: '2026-01-01T00:00:00Z',
    assigned_at: null,
  };
}

const overview = {
  experiment_id: 'e1',
  paths: [
    { path_id: 'p1', path_name: 'first path' },
    { path_id: 'p2', path_name: 'second path' },
  ],
  participants: [
    row('111111', 'unassigned', null),
    row('222222', 'assigned', 'p1'),
    row('333333', 'locked', 'p1'),
    row('444444', 'assigned', 'p2'),
  ],
} as unknown as ParticipantOverview;

const loader = vi.fn(() => overview);

function renderTab(url = '/') {
  loader.mockClear();
  const router = createMemoryRouter(
    [
      {
        path: '/',
        loader,
        shouldRevalidate: keepRosterOnFilterChange,
        Component: ParticipantsTab,
      },
    ],
    { initialEntries: [url] },
  );
  render(<RouterProvider router={router} />);
  return router;
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.localStorage.clear();
  window.sessionStorage.clear();
});

const codes = () => screen.queryAllByRole('rowheader').map((cell) => cell.textContent ?? '');

describe('participants tab summary and search', () => {
  it('toggles a status filter, clears it on a second activation and keeps whole-experiment counts', async () => {
    renderTab();
    const locked = await screen.findByRole('button', { name: /נעולים \(1\)/ });
    expect(locked.getAttribute('aria-pressed')).toBe('false');
    fireEvent.click(locked);
    expect(locked.getAttribute('aria-pressed')).toBe('true');
    expect(codes()).toEqual([expect.stringContaining('333333')]);
    expect(screen.getByRole('button', { name: /הכול \(4\)/ })).toBeTruthy();
    fireEvent.click(locked);
    expect(locked.getAttribute('aria-pressed')).toBe('false');
    expect(codes()).toHaveLength(4);
  });

  it('filters by a code substring combined with a status, without a network call, URL change or storage write', async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const log = vi.spyOn(console, 'log');
    const router = renderTab();
    const search = await screen.findByRole('textbox', { name: searchLabel });
    fireEvent.change(search, { target: { value: '2222' } });
    expect(codes()).toEqual([expect.stringContaining('222222')]);
    fireEvent.click(screen.getByRole('button', { name: /נעולים/ }));
    expect(screen.getByText(/אין משתתפים שמתאימים לסינון/)).toBeTruthy();
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(setItem).not.toHaveBeenCalled();
    expect(log).not.toHaveBeenCalled();
    // The status filter is in the URL by design. The search text never is.
    expect(router.state.location.search).toBe('?status=locked');
    expect(router.state.location.hash).toBe('');
    expect(router.state.location.state).toBeNull();
    expect(window.location.href).not.toContain('2222');
    vi.unstubAllGlobals();
  });

  it('never routes the search text to a URL, storage, request or log API (static check)', () => {
    expect(tabSource).not.toMatch(
      /useSearchParams|useNavigate|navigate\(|history\.|localStorage|sessionStorage|fetch\(|console\./,
    );
    // The URL hook writes only `status` and `path`, and uses no other output channel.
    expect(filtersSource).not.toMatch(/localStorage|sessionStorage|fetch\(|console\./);
    expect(filtersSource.match(/update\('\w+'/g)).toEqual(["update('status'", "update('path'"]);
  });
});

describe('code copy', () => {
  it('announces the copy only after the clipboard call succeeds', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderTab();
    fireEvent.click(await screen.findByRole('button', { name: /העתקת הקוד 111111/ }));
    expect(writeText).toHaveBeenCalledWith('111111');
    expect(await screen.findByText(codeCopiedText)).toBeTruthy();
  });

  it('selects the code and asks for a manual copy when the clipboard rejects or is missing', async () => {
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: vi.fn().mockRejectedValue(new Error('denied')) },
      configurable: true,
    });
    renderTab();
    fireEvent.click(await screen.findByRole('button', { name: /העתקת הקוד 111111/ }));
    expect(await screen.findByText(copyFallbackText)).toBeTruthy();
    expect(screen.queryByText(codeCopiedText)).toBeNull();
    expect(window.getSelection()?.toString()).toBe('111111');

    Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true });
    fireEvent.click(screen.getByRole('button', { name: /העתקת הקוד 222222/ }));
    await waitFor(() => expect(window.getSelection()?.toString()).toBe('222222'));
    expect(screen.queryByText(codeCopiedText)).toBeNull();
  });
});

describe('status and path filters in the URL', () => {
  const select = () => screen.findByRole('combobox', { name: pathFilterLabel });

  it('round-trips both filters through the URL, holds only status and path, and never reloads the roster', async () => {
    const router = renderTab();
    await screen.findByRole('button', { name: /נעולים/ });
    fireEvent.click(screen.getByRole('button', { name: /משויכים/ }));
    fireEvent.change(await select(), { target: { value: 'p2' } });
    fireEvent.change(screen.getByRole('textbox', { name: searchLabel }), {
      target: { value: '4444' },
    });
    expect(router.state.location.search).toBe('?status=assigned&path=p2');
    expect(codes()).toEqual([expect.stringContaining('444444')]);
    expect(loader).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: /הכול \(4\)/ })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /משויכים/ }));
    expect(router.state.location.search).toBe('?path=p2');
  });

  it('restores the filters after a reload and combines them', async () => {
    renderTab('/?status=assigned&path=p1');
    await screen.findByRole('button', { name: /נעולים/ });
    expect(codes()).toEqual([expect.stringContaining('222222')]);
    expect(((await select()) as HTMLSelectElement).value).toBe('p1');
    expect(screen.getByRole('button', { name: /משויכים/ }).getAttribute('aria-pressed')).toBe(
      'true',
    );
  });

  it('filters participants without a path', async () => {
    renderTab('/?path=none');
    await screen.findByRole('button', { name: /נעולים/ });
    expect(codes()).toEqual([expect.stringContaining('111111')]);
  });

  it('ignores an unknown status and a path that is not in this experiment', async () => {
    renderTab('/?status=bogus&path=not-a-path');
    await screen.findByRole('button', { name: /נעולים/ });
    expect(codes()).toHaveLength(4);
    expect(((await select()) as HTMLSelectElement).value).toBe('');
  });

  it('shows how to clear a filter that matches nothing', async () => {
    const router = renderTab('/?status=unassigned&path=p1');
    fireEvent.click(await screen.findByRole('button', { name: clearFiltersLabel }));
    expect(codes()).toHaveLength(4);
    expect(router.state.location.search).toBe('');
  });

  it('keeps an open creation dialog and does not reload while a filter changes', async () => {
    vi.mocked(api.readAssignmentPreview).mockReturnValue(new Promise(() => {}));
    const router = renderTab();
    fireEvent.click(await screen.findByRole('button', { name: createButtonLabel }));
    expect(await screen.findByRole('dialog')).toBeTruthy();
    // The modal hides the page from the accessibility tree; the filter is still changed under it.
    fireEvent.change(screen.getByRole('combobox', { name: pathFilterLabel, hidden: true }), {
      target: { value: 'p1' },
    });
    await waitFor(() => expect(router.state.location.search).toBe('?path=p1'));
    expect(screen.getByRole('dialog')).toBeTruthy();
    expect(loader).toHaveBeenCalledTimes(1);
  });
});
