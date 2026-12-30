// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { ParticipantOverview } from './api/participantsApi.ts';
import { codeCopiedText, copyFallbackText, searchLabel } from './messages.he.ts';
import { ParticipantsTab } from './ParticipantsTab.tsx';
import tabSource from './ParticipantsTab.tsx?raw';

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
  paths: [{ path_id: 'p1', path_name: 'first path' }],
  participants: [
    row('111111', 'unassigned', null),
    row('222222', 'assigned', 'p1'),
    row('333333', 'locked', 'p1'),
  ],
} as unknown as ParticipantOverview;

function renderTab() {
  const router = createMemoryRouter([
    { path: '/', loader: () => overview, Component: ParticipantsTab },
  ]);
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
    expect(screen.getByRole('button', { name: /הכול \(3\)/ })).toBeTruthy();
    fireEvent.click(locked);
    expect(locked.getAttribute('aria-pressed')).toBe('false');
    expect(codes()).toHaveLength(3);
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
    expect(router.state.location.search).toBe('');
    expect(router.state.location.hash).toBe('');
    expect(window.location.href).not.toContain('2222');
    vi.unstubAllGlobals();
  });

  it('never routes the search text to a URL, storage, request or log API (static check)', () => {
    expect(tabSource).not.toMatch(
      /useSearchParams|useNavigate|navigate\(|history\.|localStorage|sessionStorage|fetch\(|console\./,
    );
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
