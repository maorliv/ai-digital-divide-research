// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ActivityPage } from './ActivityPage.tsx';
import type { ActivityPayload } from './api/runtimeApi.ts';
import { runtimeCodeMessages } from './errorMessages.ts';
import { readSubmissionKey } from './submissionKeys.ts';

const ACTIVITY_ID = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';
const ANSWER = 'התשובה שלי\nשורה שנייה';
const INTERNAL_ID = '0a9b8c7d-6e5f-4a3b-8c2d-1e0f9a8b7c6d';

function payload(overrides: Partial<ActivityPayload> = {}): ActivityPayload {
  return {
    activity_id: ACTIVITY_ID,
    position: 2,
    total: 3,
    instructions: 'הוראות\nשורה שנייה <b>לא מודגש</b>',
    scenario: 'תרחיש **לא Markdown**',
    content: { task_type: 'plain_text', schema_version: 1, source_materials: 'חומר מקור' },
    ...overrides,
  };
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function stubFetch(...responses: (() => Promise<Response>)[]) {
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    void url;
    void init;
    const next = responses.shift();
    return next ? next() : Promise.reject(new TypeError('no response'));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function reply(status: number, body: unknown) {
  return () => Promise.resolve(jsonResponse(status, body));
}

const confirmation = reply(200, { submission_id: INTERNAL_ID, activity_id: ACTIVITY_ID });

function renderActivity(activity = payload()) {
  const onConfirmed = vi.fn();
  const onSuperseded = vi.fn();
  const view = render(
    <AppThemeProvider>
      <ActivityPage
        activity={activity}
        activityState="in_progress"
        onConfirmed={onConfirmed}
        onSuperseded={onSuperseded}
        onReload={() => undefined}
      />
    </AppThemeProvider>,
  );
  return { ...view, onConfirmed, onSuperseded };
}

function typeAnswer(text = ANSWER) {
  fireEvent.change(screen.getByRole('textbox', { name: 'התשובה שלך' }), {
    target: { value: text },
  });
}

function submitButton() {
  return screen.getByRole('button', { name: 'הגשה' });
}

function sentKey(fetchMock: ReturnType<typeof stubFetch>, call: number): string | null {
  return new Headers(fetchMock.mock.calls[call][1]?.headers).get('Idempotency-Key');
}

function storedValues(): string[] {
  const values: string[] = [];
  for (const storage of [sessionStorage, localStorage]) {
    for (let index = 0; index < storage.length; index += 1) {
      values.push(storage.getItem(storage.key(index) as string) ?? '');
    }
  }
  return values;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
  localStorage.clear();
});

describe('ActivityPage content', () => {
  it('renders task text as plain text with line breaks and the instructions at 18px', () => {
    renderActivity();
    const instructions = screen.getByText(/הוראות/);
    expect(instructions.textContent).toBe('הוראות\nשורה שנייה <b>לא מודגש</b>');
    expect(instructions.querySelector('b')).toBeNull();
    expect(getComputedStyle(instructions).whiteSpace).toBe('pre-wrap');
    expect(getComputedStyle(instructions).fontSize).toBe('18px');
    expect(getComputedStyle(screen.getByText(/תרחיש/)).fontSize).toBe('16px');
    expect(screen.getByText('תרחיש **לא Markdown**')).toBeTruthy();
    expect(screen.getByText('חומר מקור')).toBeTruthy();
  });

  it('renders the same editor and layout in every condition and no AI element outside the chat region', () => {
    const markups = [true, false, undefined].map((aiAccessAllowed) => {
      const { container, unmount } = renderActivity(
        payload({ ai_access_allowed: aiAccessAllowed }),
      );
      // The chat region is the one approved condition difference (10.3).
      const view = container.cloneNode(true) as HTMLElement;
      const chatRegions = view.querySelectorAll('[data-chat-host]');
      expect(chatRegions).toHaveLength(aiAccessAllowed === true ? 1 : 0);
      chatRegions.forEach((region) => region.remove());
      // React's generated element ids differ per render and are not part of the layout.
      const markup = view.innerHTML.replace(/_r_\w+_/g, 'id');
      expect(screen.getAllByRole('textbox')).toHaveLength(1);
      expect(screen.getByRole('textbox', { name: 'התשובה שלך' }).hasAttribute('disabled')).toBe(
        false,
      );
      expect(view.textContent).not.toMatch(/AI|בינה מלאכותית|צ'אט|צ׳אט|שיחה/);
      unmount();
      return markup;
    });
    expect(markups[1]).toBe(markups[0]);
    expect(markups[2]).toBe(markups[0]);
  });

  it('keeps the order, text and controls of the content and editor in every condition', () => {
    const outlines = [true, false, undefined].map((aiAccessAllowed) => {
      const { unmount } = renderActivity(payload({ ai_access_allowed: aiAccessAllowed }));
      const column = screen.getByRole('heading', { level: 1 }).parentElement as HTMLElement;
      const blocks = Array.from(column.children);
      if (aiAccessAllowed === true) {
        // The chat region is appended to the same column after the submit control, so the
        // content and the editor keep their order and their width.
        expect(blocks.at(-1)?.hasAttribute('data-chat-host')).toBe(true);
      }
      const outline = {
        blocks: blocks
          .filter((block) => !block.hasAttribute('data-chat-host'))
          .map((block) => `${block.tagName}:${block.textContent}`),
        textboxes: screen.getAllByRole('textbox').map((box) => box.getAttribute('aria-invalid')),
        buttons: screen.getAllByRole('button').map((button) => button.textContent),
      };
      unmount();
      return outline;
    });
    expect(outlines[0].blocks.length).toBeGreaterThan(3);
    expect(outlines[0].buttons).toEqual(['הגשה']);
    expect(outlines[1]).toEqual(outlines[0]);
    expect(outlines[2]).toEqual(outlines[0]);
  });

  it('does not render a content type without a view as another type', () => {
    renderActivity(payload({ content: { task_type: 'unknown_type', schema_version: 1 } }));
    expect(screen.getByText(runtimeCodeMessages.content_unavailable)).toBeTruthy();
    expect(screen.queryByRole('textbox')).toBeNull();
    expect(screen.queryByRole('button', { name: 'הגשה' })).toBeNull();
  });
});

describe('ActivityPage submission', () => {
  it('sends the answer once with a stored key, shows progress, and removes the key on confirmation', async () => {
    let release!: () => void;
    const fetchMock = stubFetch(
      () =>
        new Promise<Response>((resolve) => {
          release = () => resolve(jsonResponse(200, { submission_id: INTERNAL_ID }));
        }),
    );
    const { onConfirmed } = renderActivity();
    typeAnswer();
    fireEvent.click(submitButton());
    fireEvent.click(submitButton());
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect((submitButton() as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole('progressbar')).toBeTruthy();
    expect(screen.queryByText(/נשמרה/)).toBeNull();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(`/api/v1/runtime/activities/${ACTIVITY_ID}/submission`);
    expect(JSON.parse(String(init?.body))).toEqual({ raw_output: ANSWER });
    expect(sentKey(fetchMock, 0)).toBe(readSubmissionKey(ACTIVITY_ID));
    expect(storedValues().some((value) => value.includes('התשובה'))).toBe(false);
    release();
    await vi.waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
    expect(readSubmissionKey(ACTIVITY_ID)).toBeNull();
  });

  it.each(['submission_not_confirmed', 'submission_outcome_unknown'])(
    'keeps the key and the retry after %s and retries with the same key',
    async (code) => {
      const fetchMock = stubFetch(
        reply(503, { detail: { code, submission_id: INTERNAL_ID } }),
        confirmation,
      );
      const { onConfirmed, container } = renderActivity();
      typeAnswer();
      fireEvent.click(submitButton());
      expect(await screen.findByText(runtimeCodeMessages[code])).toBeTruthy();
      expect(container.textContent).not.toContain(INTERNAL_ID);
      expect(container.textContent).not.toContain(ACTIVITY_ID);
      const key = readSubmissionKey(ACTIVITY_ID);
      expect(key).toBe(sentKey(fetchMock, 0));
      expect((submitButton() as HTMLButtonElement).disabled).toBe(false);
      fireEvent.click(submitButton());
      await vi.waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
      expect(sentKey(fetchMock, 1)).toBe(key);
    },
  );

  it('shows the unknown-outcome message and keeps the key when no response arrives', async () => {
    stubFetch(() => Promise.reject(new TypeError('connection lost')));
    renderActivity();
    typeAnswer();
    fireEvent.click(submitButton());
    expect(await screen.findByText(runtimeCodeMessages.submission_outcome_unknown)).toBeTruthy();
    expect(readSubmissionKey(ACTIVITY_ID)).not.toBeNull();
    expect((submitButton() as HTMLButtonElement).disabled).toBe(false);
  });

  it.each(['already_submitted', 'idempotency_key_reuse', 'activity_changed'])(
    'removes the key after %s and hands the refusal to the session',
    async (code) => {
      stubFetch(reply(409, { detail: { code } }));
      const { onSuperseded, onConfirmed, container } = renderActivity();
      typeAnswer();
      fireEvent.click(submitButton());
      await vi.waitFor(() => expect(onSuperseded).toHaveBeenCalledTimes(1));
      expect(onConfirmed).not.toHaveBeenCalled();
      expect(readSubmissionKey(ACTIVITY_ID)).toBeNull();
      expect(container.textContent).not.toContain('נשמרה בהצלחה');
    },
  );

  it('stores no answer text in the browser after any outcome', async () => {
    stubFetch(reply(503, { detail: { code: 'submission_not_confirmed' } }));
    renderActivity();
    typeAnswer();
    fireEvent.click(submitButton());
    await screen.findByText(runtimeCodeMessages.submission_not_confirmed);
    expect(storedValues()).toEqual([readSubmissionKey(ACTIVITY_ID)]);
  });
});
