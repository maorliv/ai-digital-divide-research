// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import type { ActivityPayload, SessionState } from './api/runtimeApi.ts';
import { blockedMessage } from './BlockedPage.tsx';
import { storeCredential } from './credentialStore.ts';
import { runtimeCodeMessages, submissionSavedMessage } from './errorMessages.ts';
import { finishedMessage } from './FinishedPage.tsx';
import { ParticipantRuntimePage } from './ParticipantRuntimePage.tsx';

const LAST_ID = '5b1e2c3d-4f5a-4b6c-8d7e-9f0a1b2c3d4e';
const INSTRUCTIONS = 'הוראות הפעילות האחרונה';

const lastInProgress: SessionState = {
  stage: 'in_progress',
  current_activity_id: LAST_ID,
  position: 3,
  total: 3,
  activity_state: 'in_progress',
};

const lastPayload: ActivityPayload = {
  activity_id: LAST_ID,
  position: 3,
  total: 3,
  instructions: INSTRUCTIONS,
  content: { task_type: 'plain_text', schema_version: 1 },
};

function stageOnly(stage: SessionState['stage']): SessionState {
  return { stage, current_activity_id: null, position: null, total: null, activity_state: null };
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** Routes each request by path; session reads are answered in order. */
function stubServer(sessionReads: (() => Promise<Response>)[]) {
  const fetchMock = vi.fn((url: string) => {
    if (url.endsWith('/runtime/session')) {
      const next = sessionReads.shift();
      return next ? next() : Promise.reject(new TypeError('no response'));
    }
    if (url.endsWith('/runtime/activities/current/start')) {
      return Promise.resolve(jsonResponse(200, lastPayload));
    }
    if (url.endsWith('/submission')) {
      return Promise.resolve(jsonResponse(200, { submission_id: 'x', activity_id: LAST_ID }));
    }
    return Promise.reject(new TypeError('unexpected request'));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function session(state: SessionState) {
  return () => Promise.resolve(jsonResponse(200, state));
}

function renderPage() {
  storeCredential('credential');
  return render(
    <AppThemeProvider>
      <ParticipantRuntimePage />
    </AppThemeProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe('ParticipantRuntimePage finished and blocked stages', () => {
  it('shows the completion message only once the session reports the finish value', async () => {
    let finishRead!: () => void;
    stubServer([
      session(lastInProgress),
      () =>
        new Promise<Response>((resolve) => {
          finishRead = () => resolve(jsonResponse(200, stageOnly('finished')));
        }),
    ]);
    renderPage();
    expect(await screen.findByText(INSTRUCTIONS)).toBeTruthy();
    expect(screen.queryByText(finishedMessage)).toBeNull();
    fireEvent.change(screen.getByRole('textbox', { name: 'התשובה שלך' }), {
      target: { value: 'תשובה' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'הגשה' }));
    expect(await screen.findByText(submissionSavedMessage)).toBeTruthy();
    // The last confirmation alone does not finish the session view.
    expect(screen.queryByText(finishedMessage)).toBeNull();
    expect(screen.queryByText(INSTRUCTIONS)).toBeNull();
    finishRead();
    expect(await screen.findByText(finishedMessage)).toBeTruthy();
    expect(screen.queryByRole('textbox')).toBeNull();
  });

  it('does not show the completion message for a session that is not finished', async () => {
    stubServer([session(stageOnly('blocked'))]);
    renderPage();
    expect(await screen.findByText(blockedMessage)).toBeTruthy();
    expect(screen.queryByText(finishedMessage)).toBeNull();
  });

  it('shows the editor of the activity again after a refused credential and re-entry', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.endsWith('/runtime/session')) {
          return Promise.resolve(jsonResponse(200, lastInProgress));
        }
        if (url.endsWith('/runtime/activities/current/start')) {
          return Promise.resolve(jsonResponse(200, lastPayload));
        }
        if (url.endsWith('/submission')) {
          return Promise.resolve(jsonResponse(401, { detail: { code: 'invalid_credential' } }));
        }
        if (url.endsWith('/runtime/entry')) {
          return Promise.resolve(
            jsonResponse(200, { credential: 'renewed', session: lastInProgress }),
          );
        }
        return Promise.reject(new TypeError('unexpected request'));
      }),
    );
    renderPage();
    expect(await screen.findByText(INSTRUCTIONS)).toBeTruthy();
    fireEvent.change(screen.getByRole('textbox', { name: 'התשובה שלך' }), {
      target: { value: 'תשובה' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'הגשה' }));
    fireEvent.change(await screen.findByLabelText(/קוד משתתף/), { target: { value: 'P-1234' } });
    fireEvent.click(screen.getByRole('button', { name: 'כניסה' }));
    fireEvent.click(await screen.findByRole('button', { name: 'המשך' }));
    expect(await screen.findByRole('textbox', { name: 'התשובה שלך' })).toBeTruthy();
    expect(screen.getByText(INSTRUCTIONS)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'ניסיון חוזר' })).toBeNull();
  });

  it('shows a blocked path with no content, no editor and no way to advance', async () => {
    const fetchMock = stubServer([session(stageOnly('blocked'))]);
    const { container } = renderPage();
    expect(await screen.findByText(blockedMessage)).toBeTruthy();
    expect(screen.queryByRole('textbox')).toBeNull();
    expect(screen.queryByRole('button')).toBeNull();
    expect(container.textContent).not.toContain(INSTRUCTIONS);
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(['/api/v1/runtime/session']);
  });
});

describe('ParticipantRuntimePage content that fails to render', () => {
  const tabs = { plan_details: 'א', domestic_browsing: 'ב', clarifications: 'ג', countries: [] };
  const offer = (name: string) => ({
    company: 'חברה',
    plan_name: name,
    advertised_price: '30',
    data_allowance: '50GB',
    marketing_text: 'שיווק',
    tabs,
  });
  const content = (offers?: unknown) => ({
    ...lastPayload,
    content: { task_type: 'mobile_plan', schema_version: 1, offers },
  });

  it('withholds the editor and resumes the same activity on retry', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const starts: unknown[] = [];
    const answers = [content(), content(), content([offer('חבילה א'), offer('חבילה ב')])];
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/runtime/session')) {
        return Promise.resolve(jsonResponse(200, lastInProgress));
      }
      if (url.endsWith('/runtime/activities/current/start')) {
        starts.push(JSON.parse(String(init?.body)));
        return Promise.resolve(jsonResponse(200, answers.shift()));
      }
      return Promise.reject(new TypeError('unexpected request'));
    });
    vi.stubGlobal('fetch', fetchMock);
    renderPage();
    const retry = await screen.findByRole('button', { name: 'ניסיון חוזר' });
    expect(screen.getByText(runtimeCodeMessages.content_unavailable)).toBeTruthy();
    expect(screen.queryByRole('textbox')).toBeNull();
    // The failure alone sends nothing: one session read and one start so far.
    expect(fetchMock).toHaveBeenCalledTimes(2);

    // Content that fails again leaves the error and the retry in place.
    fireEvent.click(retry);
    await waitFor(() => expect(starts).toHaveLength(2));
    fireEvent.click(await screen.findByRole('button', { name: 'ניסיון חוזר' }));

    await waitFor(() => expect(screen.queryAllByRole('region')).toHaveLength(2));
    expect(screen.getByRole('textbox', { name: 'התשובה שלך' })).toBeTruthy();
    expect(screen.queryByText(runtimeCodeMessages.content_unavailable)).toBeNull();
    // Every start names the activity in progress, so the server resumes it and writes nothing.
    expect(starts).toEqual([1, 2, 3].map(() => ({ expected_activity_id: LAST_ID })));
    vi.restoreAllMocks();
  });
});
