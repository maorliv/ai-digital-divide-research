// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ActivityPage } from './ActivityPage.tsx';
import type { ActivityPayload, SessionState } from './api/runtimeApi.ts';
import { storeCredential } from './credentialStore.ts';
import { submissionSavedMessage } from './errorMessages.ts';
import { ParticipantRuntimePage } from './ParticipantRuntimePage.tsx';

const FIRST_ID = '1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d';
const SECOND_ID = '6f5e4d3c-2b1a-4c9d-8e7f-6a5b4c3d2e1f';

function activityPayload(id: string, position: number): ActivityPayload {
  return {
    activity_id: id,
    position,
    total: 2,
    instructions: `הוראות ${position}`,
    content: { task_type: 'plain_text', schema_version: 1 },
  };
}

function inProgress(id: string, position: number): SessionState {
  return {
    stage: 'in_progress',
    current_activity_id: id,
    position,
    total: 2,
    activity_state: 'in_progress',
  };
}

const readyForSecond: SessionState = {
  stage: 'ready_to_start',
  current_activity_id: SECOND_ID,
  position: 2,
  total: 2,
  activity_state: 'not_started',
};

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** Session reads and starts are answered in order; a submission is confirmed. */
function stubServer(sessions: unknown[], starts: unknown[] = []) {
  const fetchMock = vi.fn((url: string) => {
    if (url.endsWith('/runtime/session')) {
      const next = sessions.shift();
      return next ? Promise.resolve(jsonResponse(200, next)) : new Promise<Response>(() => {});
    }
    if (url.endsWith('/runtime/activities/current/start')) {
      return Promise.resolve(jsonResponse(200, starts.shift()));
    }
    if (url.endsWith('/submission')) {
      return Promise.resolve(jsonResponse(200, { submission_id: 'x' }));
    }
    return Promise.reject(new TypeError('unexpected request'));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderFlow() {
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
  document.title = '';
});

describe('participant stage focus and titles', () => {
  it('names the entry page and leaves focus alone on the first view', () => {
    stubServer([]);
    renderFlow();
    expect(screen.getByRole('heading', { level: 1, name: 'כניסה למחקר' })).toBeTruthy();
    expect(document.title).toBe('כניסה למחקר');
    expect(document.activeElement).toBe(document.body);
  });

  it('announces a wait once and shows no second spinner name', () => {
    storeCredential('credential');
    stubServer([]);
    renderFlow();
    expect(screen.getByRole('status').textContent).toBe('טוען…');
    expect(screen.queryByRole('progressbar')).toBeNull();
  });

  it('moves focus to each new stage without ever focusing a control', async () => {
    storeCredential('credential');
    const fetchMock = stubServer(
      [inProgress(FIRST_ID, 1), readyForSecond],
      [activityPayload(FIRST_ID, 1), activityPayload(SECOND_ID, 2)],
    );
    renderFlow();

    const first = await screen.findByRole('heading', { level: 1, name: 'פעילות 1 מתוך 2' });
    await waitFor(() => expect(document.activeElement).toBe(first));
    expect(document.title).toBe('פעילות 1 מתוך 2');

    fireEvent.change(screen.getByRole('textbox', { name: 'התשובה שלך' }), {
      target: { value: 'תשובה' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'הגשה' }));

    // The confirmation stage has no heading: the stage itself, with its notice, gets the focus.
    const next = await screen.findByRole('button', { name: 'המשך לפעילות הבאה' });
    await waitFor(() =>
      expect(document.activeElement?.textContent).toContain(submissionSavedMessage),
    );
    expect(document.activeElement?.tagName).not.toBe('BUTTON');
    expect(document.activeElement?.contains(next)).toBe(true);
    // Focus alone starts nothing: only the session read and one start were sent so far.
    expect(fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/start'))).toHaveLength(1);

    fireEvent.click(next);
    const second = await screen.findByRole('heading', { level: 1, name: 'פעילות 2 מתוך 2' });
    await waitFor(() => expect(document.activeElement).toBe(second));
    expect(document.title).toBe('פעילות 2 מתוך 2');
  });

  it('focuses the heading of the finished stage and names the tab after it', async () => {
    storeCredential('credential');
    stubServer([
      {
        stage: 'finished',
        current_activity_id: null,
        position: null,
        total: null,
        activity_state: null,
      },
    ]);
    renderFlow();
    const heading = await screen.findByRole('heading', { level: 1, name: 'סיום' });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(document.title).toBe('סיום');
  });
});

describe('activity title parity', () => {
  it('gives the same tab title in every condition', () => {
    const titles = [true, false, undefined].map((aiAccessAllowed) => {
      stubServer([]);
      const { unmount } = render(
        <AppThemeProvider>
          <ActivityPage
            activity={{ ...activityPayload(FIRST_ID, 1), ai_access_allowed: aiAccessAllowed }}
            activityState="in_progress"
            onConfirmed={() => undefined}
            onSuperseded={() => undefined}
            onReload={() => undefined}
          />
        </AppThemeProvider>,
      );
      const title = document.title;
      unmount();
      return title;
    });
    expect(titles).toEqual(['פעילות 1 מתוך 2', 'פעילות 1 מתוך 2', 'פעילות 1 מתוך 2']);
  });
});
