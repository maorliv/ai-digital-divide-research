// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ChatPanel } from './index.ts';
import { chatMessages } from './messages.he.ts';
import { FakeChatServer } from './testing/fakeChatServer.ts';

const A1 = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';
const A2 = 'c1b2a3d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d';

function startServer(active: string[]) {
  const server = new FakeChatServer(active);
  vi.stubGlobal('fetch', vi.fn(server.fetch));
  return server;
}

function panel(activityId: string) {
  return (
    <AppThemeProvider>
      <ChatPanel activityId={activityId} />
    </AppThemeProvider>
  );
}

function composerIn(scope: HTMLElement) {
  return within(scope).queryByRole('textbox', {
    name: chatMessages.composerLabel,
  }) as HTMLTextAreaElement | null;
}

function sendFrom(scope: HTMLElement, text: string) {
  fireEvent.change(composerIn(scope) as HTMLTextAreaElement, { target: { value: text } });
  fireEvent.click(within(scope).getByRole('button', { name: chatMessages.send }));
}

/** Only the Hebrew unavailable notice: no label, input, conversation or control (F-4). */
function expectUnavailable(scope: HTMLElement) {
  expect(within(scope).getByText(chatMessages.unavailable)).toBeTruthy();
  expect(within(scope).queryByText(chatMessages.label)).toBeNull();
  expect(within(scope).queryAllByRole('textbox')).toHaveLength(0);
  expect(within(scope).queryAllByRole('listitem')).toHaveLength(0);
  expect(within(scope).queryAllByRole('button')).toHaveLength(0);
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('ChatPanel refusal (F-4)', () => {
  it.each([401, 403])(
    'a %i on the history read shows only the unavailable notice',
    async (status) => {
      vi.stubGlobal(
        'fetch',
        vi.fn(() =>
          Promise.resolve(
            new Response(JSON.stringify({ detail: { code: 'chat_unavailable' } }), { status }),
          ),
        ),
      );
      const { container } = render(panel(A1));
      await screen.findByText(chatMessages.unavailable);
      expectUnavailable(container);
    },
  );

  it('a refused send hides the conversation, disables input and offers no retry', async () => {
    const server = startServer([A1]);
    const { container } = render(panel(A1));
    await screen.findByRole('textbox', { name: chatMessages.composerLabel });
    sendFrom(container, 'שאלה ראשונה');
    await act(() => server.sends[0].respond());
    expect(screen.getAllByRole('listitem')).toHaveLength(2);

    server.end(A1);
    sendFrom(container, 'שאלה שנייה');
    await act(() => server.sends[1].respond());

    expectUnavailable(container);
    expect(container.textContent).not.toContain('שאלה ראשונה');
  });
});

describe('ChatPanel mock label (F-8, 14.23)', () => {
  /** Exactly one mock label and the composer, as in every state where chat is available. */
  function expectAvailable(scope: HTMLElement) {
    expect(within(scope).getAllByText(chatMessages.label)).toHaveLength(1);
    expect(composerIn(scope)).not.toBeNull();
  }

  it('the label and the input exist in the available states and vanish on a refusal', async () => {
    const server = startServer([A1]);
    const { container } = render(panel(A1));
    await screen.findByRole('textbox', { name: chatMessages.composerLabel });
    expectAvailable(container);

    sendFrom(container, ' ');
    expect(within(container).getByText(chatMessages.blankContent)).toBeTruthy();
    expectAvailable(container);

    sendFrom(container, 'שאלה');
    expect(within(container).getByText(chatMessages.pending)).toBeTruthy();
    expectAvailable(container);

    await act(() => server.sends[0].reply(503, { detail: { code: 'technical_failure' } }));
    expect(within(container).getByText(chatMessages.sendFailed)).toBeTruthy();
    expectAvailable(container);

    server.end(A1);
    fireEvent.click(within(container).getByRole('button', { name: chatMessages.retry }));
    await act(() => server.sends[1].respond());
    expectUnavailable(container);
  });
});

describe('ChatPanel discards late responses (F-2)', () => {
  it('discards a response that arrives after the activity changed', async () => {
    const server = startServer([A1, A2]);
    const { container, rerender } = render(panel(A1));
    await screen.findByRole('textbox', { name: chatMessages.composerLabel });
    sendFrom(container, 'שאלה של פעילות 1');

    rerender(panel(A2));
    await screen.findByText(chatMessages.empty);
    expect(server.sends[0].signal?.aborted).toBe(true);
    await act(() => server.sends[0].respond());

    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
    expect(container.textContent).not.toContain('שאלה של פעילות 1');
    expect(screen.queryByText(chatMessages.pending)).toBeNull();
    expect(composerIn(container)?.readOnly).toBe(false);
  });

  it('discards a response that arrives after unmount', async () => {
    const server = startServer([A1]);
    const { container, unmount } = render(panel(A1));
    await screen.findByRole('textbox', { name: chatMessages.composerLabel });
    sendFrom(container, 'שאלה');
    unmount();

    expect(server.sends[0].signal?.aborted).toBe(true);
    await act(() => server.sends[0].respond());
    expect(container.textContent).toBe('');
  });

  it('a response after chat became unavailable is discarded and never re-enables the input', async () => {
    const server = startServer([A1]);
    const { container, rerender } = render(panel(A1));
    await screen.findByRole('textbox', { name: chatMessages.composerLabel });
    sendFrom(container, 'שאלה');
    server.sends[0].commit();

    // The host moves on to an activity for which chat is refused.
    rerender(panel(A2));
    await screen.findByText(chatMessages.unavailable);
    await act(() => server.sends[0].respond());

    expectUnavailable(container);
  });
});

/**
 * Two tabs of one participant on one activity. Tab A hosts the fake Runtime with its editor and
 * submit control; tab B shows only the panel and has no cross-tab channel (F-9).
 */
function TwoTabs({
  server,
  tabBMounted = true,
}: {
  server: FakeChatServer;
  tabBMounted?: boolean;
}) {
  const [submitted, setSubmitted] = useState(false);
  const [answer, setAnswer] = useState('');
  return (
    <AppThemeProvider>
      <section data-testid="tab-a">
        <label>
          תשובה למשימה
          <textarea value={answer} onChange={(event) => setAnswer(event.target.value)} />
        </label>
        <button
          type="button"
          disabled={submitted}
          onClick={() => {
            // The submission commits at once and never waits for chat.
            server.end(A1);
            setSubmitted(true);
          }}
        >
          הגשה
        </button>
        {/* Runtime unmounts the panel once the activity leaves in_progress. */}
        {!submitted && <ChatPanel activityId={A1} />}
        {submitted && <p>ההגשה נשמרה</p>}
      </section>
      <section data-testid="tab-b">{tabBMounted && <ChatPanel activityId={A1} />}</section>
    </AppThemeProvider>
  );
}

async function renderTwoTabs(server: FakeChatServer) {
  const view = render(<TwoTabs server={server} />);
  const tabA = screen.getByTestId('tab-a');
  const tabB = screen.getByTestId('tab-b');
  await within(tabA).findByRole('textbox', { name: chatMessages.composerLabel });
  await within(tabB).findByRole('textbox', { name: chatMessages.composerLabel });
  return { ...view, tabA, tabB };
}

function submitTabA(tabA: HTMLElement) {
  const submit = within(tabA).getByRole('button', { name: 'הגשה' }) as HTMLButtonElement;
  expect(submit.disabled).toBe(false);
  fireEvent.click(submit);
  expect(within(tabA).getByText('ההגשה נשמרה')).toBeTruthy();
}

describe('ChatPanel in two tabs (F-9)', () => {
  it('ordering 1: a turn stored before the submission commits may still show in tab B', async () => {
    const server = startServer([A1]);
    const { tabA, tabB } = await renderTwoTabs(server);
    sendFrom(tabB, 'שאלה מלשונית ב');
    server.sends[0].commit();

    submitTabA(tabA);
    expect(within(tabB).getByText(chatMessages.pending)).toBeTruthy();
    await act(() => server.sends[0].respond());

    // The documented limitation: the turn was authorized before the end and is shown once.
    const texts = within(tabB)
      .getAllByRole('listitem')
      .map((item) => item.querySelector('[data-message-text]')?.textContent);
    expect(texts).toEqual(['שאלה מלשונית ב', 'תשובה מדומה 2']);
    expect(server.stored(A1)).toHaveLength(2);

    // The next request learns of the end.
    sendFrom(tabB, 'עוד שאלה');
    await act(() => server.sends[1].respond());
    expectUnavailable(tabB);
    expect(server.stored(A1)).toHaveLength(2);
  });

  it('ordering 2: after the submission commits, tab B is refused and shows nothing', async () => {
    const server = startServer([A1]);
    const { tabA, tabB } = await renderTwoTabs(server);
    sendFrom(tabB, 'שאלה מלשונית ב');

    // Tab B's request is in flight but reaches authorization only after the commit.
    submitTabA(tabA);
    await act(() => server.sends[0].respond());

    expectUnavailable(tabB);
    expect(server.stored(A1)).toHaveLength(0);
  });

  it('after tab B learned of the end by unmount, a late response is discarded', async () => {
    const server = startServer([A1]);
    const { tabA, tabB, rerender } = await renderTwoTabs(server);
    sendFrom(tabB, 'שאלה מלשונית ב');
    server.sends[0].commit();
    submitTabA(tabA);

    rerender(<TwoTabs server={server} tabBMounted={false} />);
    expect(server.sends[0].signal?.aborted).toBe(true);
    await act(() => server.sends[0].respond());

    expect(tabB.textContent).toBe('');
    expect(within(tabA).getByText('ההגשה נשמרה')).toBeTruthy();
  });
});
