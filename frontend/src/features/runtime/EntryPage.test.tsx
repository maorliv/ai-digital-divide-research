// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { readSession } from './api/runtimeApi.ts';
import { readCredential } from './credentialStore.ts';
import { EntryPage } from './EntryPage.tsx';
import { runtimeCodeMessages } from './errorMessages.ts';

const CREDENTIAL = 'secret-credential-value';
const CODE = 'P-1234';
const bootstrap = {
  stage: 'ready_to_start',
  current_activity_id: null,
  position: null,
  total: null,
  activity_state: null,
};

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
  localStorage.clear();
});

function renderEntry() {
  const onEntered = vi.fn();
  render(
    <AppThemeProvider>
      <EntryPage onEntered={onEntered} />
    </AppThemeProvider>,
  );
  fireEvent.change(screen.getByLabelText(/קוד משתתף/), { target: { value: CODE } });
  return onEntered;
}

describe('EntryPage', () => {
  it('sends the code only in the body and keeps the credential out of URLs and localStorage', async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      void init;
      return Promise.resolve(
        url.endsWith('/runtime/entry')
          ? jsonResponse(200, { credential: CREDENTIAL, session: bootstrap })
          : jsonResponse(200, bootstrap),
      );
    });
    vi.stubGlobal('fetch', fetchMock);
    const onEntered = renderEntry();

    fireEvent.click(screen.getByRole('button', { name: 'כניסה' }));
    await vi.waitFor(() => expect(onEntered).toHaveBeenCalledWith(bootstrap));

    const [entryUrl, entryInit] = fetchMock.mock.calls[0];
    expect(entryUrl).toBe('/api/v1/runtime/entry');
    expect(entryUrl).not.toContain(CODE);
    expect(JSON.parse(String(entryInit?.body))).toEqual({ participant_code: CODE });

    await readSession();
    const [sessionUrl, sessionInit] = fetchMock.mock.calls[1];
    expect(new Headers(sessionInit?.headers).get('Authorization')).toBe(`Bearer ${CREDENTIAL}`);
    for (const [url] of fetchMock.mock.calls) {
      expect(url).not.toContain(CREDENTIAL);
    }
    expect(sessionUrl).not.toContain(CREDENTIAL);
    expect(window.location.href).not.toContain(CREDENTIAL);
    expect(readCredential()).toBe(CREDENTIAL);
    expect(localStorage.length).toBe(0);
  });

  it('shows the central Hebrew message for an unknown code and stores no credential', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(jsonResponse(404, { detail: { code: 'unknown_code' } }))),
    );
    const onEntered = renderEntry();
    fireEvent.click(screen.getByRole('button', { name: 'כניסה' }));
    expect(await screen.findByText(runtimeCodeMessages.unknown_code)).toBeTruthy();
    expect(onEntered).not.toHaveBeenCalled();
    expect(sessionStorage.length).toBe(0);
  });
});
