// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi, type Mock } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ActivityPage } from './ActivityPage.tsx';
import type { ActivityPayload, SessionState } from './api/runtimeApi.ts';

/*
 * The real Runtime host with the real `ChatPanel` (Spec 04, Task 7.1). Only the network is
 * fake: one server answers both the chat endpoints and the Runtime submission, and it ends the
 * activity for chat when the submission commits. Texts are matched literally, because Runtime
 * imports nothing of `ai-interaction` except `ChatPanel`.
 */

const ACTIVITY_ID = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';
const NEXT_ID = '5b1e2c3d-4f5a-4b6c-8d7e-9f0a1b2c3d4e';
const LABEL = "צ'אט מדומה – תשובות סינתטיות לצורכי הדגמה";
const UNAVAILABLE = "הצ'אט אינו זמין כרגע.";
const PENDING = 'ממתין לתשובה…';
const COMPOSER = 'הודעה';
const SEND = 'שליחה';
const EDITOR = 'התשובה שלך';
const SUBMIT = 'הגשה';

// Records what the host passes, then renders the real component with exactly those props.
const panel = vi.hoisted(() => ({
  mounts: [] as string[],
  unmounts: [] as string[],
  propNames: [] as string[],
}));

vi.mock('../ai-interaction/index.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../ai-interaction/index.ts')>();
  const { useEffect } = await import('react');
  function RecordedChatPanel(props: { activityId: string }) {
    const { activityId } = props;
    const propNames = Object.keys(props).join(',');
    useEffect(() => {
      panel.mounts.push(activityId);
      panel.propNames.push(propNames);
      return () => {
        panel.unmounts.push(activityId);
      };
    }, [activityId, propNames]);
    return <actual.ChatPanel {...props} />;
  }
  return { ...actual, ChatPanel: RecordedChatPanel };
});

interface Message {
  interaction_id: string;
  sequence: number;
  sender: 'participant' | 'assistant';
  content: string;
  created_at: string;
}

interface PendingSend {
  signal: AbortSignal | null | undefined;
  /** The server authorizes the request now: stored if the activity is active, else refused. */
  commit(): void;
  /** The response reaches the client, after a commit if none happened yet. */
  respond(): Promise<void>;
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const CHAT_URL = /^\/api\/v1\/ai-interaction\/activities\/([^/]+)\/messages$/;
const SUBMISSION_URL = /^\/api\/v1\/runtime\/activities\/([^/]+)\/submission$/;
type OnConfirmed = Mock<() => void>;

const REFUSAL = { status: 403, body: { detail: { code: 'chat_unavailable' } } };

/** One backend for both tabs: chat is authorized against the state when the server reads it. */
class FakeBackend {
  readonly sends: PendingSend[] = [];
  readonly submissions: string[] = [];
  private readonly active = new Set<string>([ACTIVITY_ID]);
  private readonly conversations = new Map<string, Message[]>();
  readonly fetch = vi.fn((url: string, init?: RequestInit) => this.handle(url, init));

  stored(activityId: string): Message[] {
    return this.conversations.get(activityId) ?? [];
  }

  chatCalls() {
    return this.fetch.mock.calls.filter(([url]) => CHAT_URL.test(url));
  }

  private handle(url: string, init?: RequestInit): Promise<Response> {
    const submission = SUBMISSION_URL.exec(url);
    if (submission) {
      // The submission commits at once and never waits for a pending chat request.
      this.active.delete(submission[1]);
      this.submissions.push(submission[1]);
      return Promise.resolve(
        jsonResponse(200, { submission_id: NEXT_ID, activity_id: submission[1] }),
      );
    }
    const chat = CHAT_URL.exec(url);
    if (!chat) {
      return Promise.reject(new TypeError(`unexpected request ${url}`));
    }
    const activityId = chat[1];
    if (init?.method === 'GET') {
      return Promise.resolve(
        this.active.has(activityId)
          ? jsonResponse(200, { messages: this.stored(activityId) })
          : jsonResponse(REFUSAL.status, REFUSAL.body),
      );
    }
    const content = (JSON.parse(init?.body as string) as { content: string }).content;
    return new Promise((resolve) => {
      let outcome: { status: number; body: unknown } | null = null;
      const commit = () => {
        outcome ??= this.store(activityId, content);
      };
      this.sends.push({
        signal: init?.signal,
        commit,
        respond: async () => {
          commit();
          const { status, body } = outcome as { status: number; body: unknown };
          resolve(jsonResponse(status, body));
          // Let the client's promise chain run before the test asserts.
          await new Promise((settle) => setTimeout(settle, 0));
        },
      });
    });
  }

  private store(activityId: string, content: string) {
    if (!this.active.has(activityId)) {
      return REFUSAL;
    }
    const conversation = this.stored(activityId);
    const message = (sequence: number, sender: Message['sender'], text: string): Message => ({
      interaction_id: `${activityId}-${sequence}`,
      sequence,
      sender,
      content: text,
      created_at: '2027-01-02T10:00:00Z',
    });
    const participant = message(conversation.length + 1, 'participant', content);
    const assistant = message(conversation.length + 2, 'assistant', 'תשובה מדומה');
    this.conversations.set(activityId, [...conversation, participant, assistant]);
    return {
      status: 200,
      body: { participant_message: participant, assistant_message: assistant },
    };
  }
}

function startBackend() {
  const backend = new FakeBackend();
  vi.stubGlobal('fetch', backend.fetch);
  return backend;
}

function payload(overrides: Partial<ActivityPayload> = {}): ActivityPayload {
  return {
    activity_id: ACTIVITY_ID,
    position: 1,
    total: 2,
    instructions: 'הוראות',
    content: { task_type: 'plain_text', schema_version: 1 },
    ai_access_allowed: true,
    ...overrides,
  };
}

function activityPage(
  activity: ActivityPayload,
  activityState: SessionState['activity_state'],
  onConfirmed: OnConfirmed = vi.fn(),
) {
  return (
    <ActivityPage
      activity={activity}
      activityState={activityState}
      onConfirmed={onConfirmed}
      onSuperseded={vi.fn()}
      onReload={() => undefined}
    />
  );
}

function composerIn(scope: HTMLElement) {
  return within(scope).queryByRole('textbox', { name: COMPOSER }) as HTMLTextAreaElement | null;
}

function sendFrom(scope: HTMLElement, text: string) {
  fireEvent.change(composerIn(scope) as HTMLTextAreaElement, { target: { value: text } });
  fireEvent.click(within(scope).getByRole('button', { name: SEND }));
}

async function submitFrom(scope: HTMLElement, onConfirmed: OnConfirmed) {
  const submit = within(scope).getByRole('button', { name: SUBMIT }) as HTMLButtonElement;
  expect(submit.disabled).toBe(false);
  fireEvent.change(within(scope).getByRole('textbox', { name: EDITOR }), {
    target: { value: 'תשובה' },
  });
  fireEvent.click(submit);
  await vi.waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
}

/** What the chat region of one tab shows, in the words of the stale-tab record. */
function chatView(scope: HTMLElement): string {
  if (within(scope).queryByText(UNAVAILABLE)) {
    return 'unavailable';
  }
  if (!within(scope).queryByText(LABEL)) {
    return 'no chat';
  }
  const messages = within(scope).queryAllByRole('listitem').length;
  const pending = within(scope).queryByText(PENDING) ? ', pending' : '';
  const input = composerIn(scope)?.readOnly === false ? ', input enabled' : '';
  return `${messages} messages${pending}${input}`;
}

function expectRuntimeControlsUsable(scope: HTMLElement) {
  const editor = within(scope).getByRole('textbox', { name: EDITOR }) as HTMLTextAreaElement;
  const submit = within(scope).getByRole('button', { name: SUBMIT }) as HTMLButtonElement;
  expect(editor.disabled).toBe(false);
  expect(submit.disabled).toBe(false);
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
  panel.mounts.length = 0;
  panel.unmounts.length = 0;
  panel.propNames.length = 0;
});

describe('the real ChatPanel in the real Runtime host', () => {
  it('mounts with only the activity id and shows exactly one mock label in an eligible activity', async () => {
    const backend = startBackend();
    const { container } = render(
      <AppThemeProvider>{activityPage(payload(), 'in_progress')}</AppThemeProvider>,
    );
    await screen.findByRole('textbox', { name: COMPOSER });

    expect(panel.mounts).toEqual([ACTIVITY_ID]);
    expect(panel.propNames).toEqual(['activityId']);
    expect(container.querySelectorAll('[data-chat-host]')).toHaveLength(1);
    expect(screen.getAllByText(LABEL)).toHaveLength(1);
    expect(backend.chatCalls().map(([url, init]) => [url, init?.method])).toEqual([
      [`/api/v1/ai-interaction/activities/${ACTIVITY_ID}/messages`, 'GET'],
    ]);
    expectRuntimeControlsUsable(container);
  });

  it.each<[string, Partial<ActivityPayload>, SessionState['activity_state']]>([
    ['Full V1 is off', { ai_access_allowed: undefined }, 'in_progress'],
    ['access is false', { ai_access_allowed: false }, 'in_progress'],
    ['the activity is not started', {}, 'not_started'],
    ['the activity is completed', {}, 'completed'],
  ])('shows no chat element and makes no chat request when %s', (_, overrides, state) => {
    const backend = startBackend();
    const { container } = render(
      <AppThemeProvider>{activityPage(payload(overrides), state)}</AppThemeProvider>,
    );

    expect(container.querySelector('[data-chat-host]')).toBeNull();
    expect(screen.queryByText(LABEL)).toBeNull();
    expect(composerIn(container)).toBeNull();
    expect(panel.mounts).toEqual([]);
    expect(backend.chatCalls()).toHaveLength(0);
    expectRuntimeControlsUsable(container);
  });

  it('unmounts on the confirmation, aborts the pending send and never shows its response', async () => {
    const backend = startBackend();
    const onConfirmed: OnConfirmed = vi.fn();
    const { container } = render(
      <AppThemeProvider>{activityPage(payload(), 'in_progress', onConfirmed)}</AppThemeProvider>,
    );
    await screen.findByRole('textbox', { name: COMPOSER });
    sendFrom(container, 'שאלה');
    backend.sends[0].commit();

    // The submission is confirmed while the chat request is still pending.
    await submitFrom(container, onConfirmed);
    await vi.waitFor(() => expect(panel.unmounts).toEqual([ACTIVITY_ID]));
    expect(backend.sends[0].signal?.aborted).toBe(true);
    await act(() => backend.sends[0].respond());

    expect(chatView(container)).toBe('no chat');
    expect(container.querySelector('[data-chat-host]')).toBeNull();
    // One history read and the one send; nothing after the confirmation.
    expect(backend.chatCalls()).toHaveLength(2);
  });
});

/*
 * F-9 against the real host: two tabs of one participant on the same activity, each a real
 * `ActivityPage` with its real `ChatPanel`, and no cross-tab channel. Tab A submits; tab B learns
 * of the completion only by a refusal of its own chat request or by its host unmounting the
 * panel. The record of each test is the stale-tab window: what tab B showed from tab A's
 * confirmation until tab B learned of it.
 */
function twoTabs(onConfirmedA: OnConfirmed, tabBState: SessionState['activity_state']) {
  return (
    <AppThemeProvider>
      <section data-testid="tab-a">{activityPage(payload(), 'in_progress', onConfirmedA)}</section>
      <section data-testid="tab-b">{activityPage(payload(), tabBState)}</section>
    </AppThemeProvider>
  );
}

async function renderTwoTabs() {
  const onConfirmedA: OnConfirmed = vi.fn();
  const view = render(twoTabs(onConfirmedA, 'in_progress'));
  const tabA = screen.getByTestId('tab-a');
  const tabB = screen.getByTestId('tab-b');
  await within(tabA).findByRole('textbox', { name: COMPOSER });
  await within(tabB).findByRole('textbox', { name: COMPOSER });
  return { ...view, tabA, tabB, onConfirmedA };
}

describe('two tabs against the real host (F-9)', () => {
  it('ordering 1: a turn authorized before the commit shows in tab B until its next request is refused', async () => {
    const backend = startBackend();
    const { tabA, tabB, onConfirmedA } = await renderTwoTabs();
    const staleWindow: string[] = [];
    sendFrom(tabB, 'שאלה מלשונית ב');
    // Tab B's request is authorized before tab A's submission commits.
    backend.sends[0].commit();

    await submitFrom(tabA, onConfirmedA);
    expect(chatView(tabA)).toBe('no chat');
    staleWindow.push(`tab A confirmed: ${chatView(tabB)}`);

    await act(() => backend.sends[0].respond());
    staleWindow.push(`authorized response arrives: ${chatView(tabB)}`);
    expectRuntimeControlsUsable(tabB);

    sendFrom(tabB, 'עוד שאלה');
    await act(() => backend.sends[1].respond());
    staleWindow.push(`next request refused: ${chatView(tabB)}`);

    expect(staleWindow).toEqual([
      'tab A confirmed: 0 messages, pending',
      'authorized response arrives: 2 messages, input enabled',
      'next request refused: unavailable',
    ]);
    expect(backend.stored(ACTIVITY_ID).map((message) => message.sender)).toEqual([
      'participant',
      'assistant',
    ]);
    expect(backend.submissions).toEqual([ACTIVITY_ID]);
  });

  it('ordering 2: a request read after the commit is refused and tab B shows no content', async () => {
    const backend = startBackend();
    const { tabA, tabB, onConfirmedA } = await renderTwoTabs();
    const staleWindow: string[] = [];
    sendFrom(tabB, 'שאלה מלשונית ב');

    // Tab A submits while tab B's request is pending; the server reads it only after the commit.
    await submitFrom(tabA, onConfirmedA);
    staleWindow.push(`tab A confirmed: ${chatView(tabB)}`);
    await act(() => backend.sends[0].respond());
    staleWindow.push(`request refused: ${chatView(tabB)}`);

    expect(staleWindow).toEqual([
      'tab A confirmed: 0 messages, pending',
      'request refused: unavailable',
    ]);
    expect(tabB.textContent).not.toContain('שאלה מלשונית ב');
    expect(screen.queryAllByText(LABEL)).toHaveLength(0);
    expect(backend.stored(ACTIVITY_ID)).toEqual([]);
  });

  it('after tab B learned of the end by unmount, a late authorized response is discarded', async () => {
    const backend = startBackend();
    const { tabA, tabB, onConfirmedA, rerender } = await renderTwoTabs();
    const staleWindow: string[] = [];
    sendFrom(tabB, 'שאלה מלשונית ב');
    backend.sends[0].commit();

    await submitFrom(tabA, onConfirmedA);
    staleWindow.push(`tab A confirmed: ${chatView(tabB)}`);
    // Tab B's Runtime learns that the activity is completed, for example after a reload.
    rerender(twoTabs(onConfirmedA, 'completed'));
    staleWindow.push(`tab B host unmounts the panel: ${chatView(tabB)}`);
    expect(backend.sends[0].signal?.aborted).toBe(true);
    await act(() => backend.sends[0].respond());
    staleWindow.push(`late response arrives: ${chatView(tabB)}`);

    expect(staleWindow).toEqual([
      'tab A confirmed: 0 messages, pending',
      'tab B host unmounts the panel: no chat',
      'late response arrives: no chat',
    ]);
    // The turn is stored, as authorized before the commit, and never shown after the end.
    expect(backend.stored(ACTIVITY_ID)).toHaveLength(2);
    expect(tabB.textContent).not.toContain('תשובה מדומה');
  });
});
