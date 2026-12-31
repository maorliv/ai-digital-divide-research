// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import type { ChatTurnResponse } from './api/chatApi.ts';
import { ChatPanel } from './index.ts';
import { chatMessages } from './messages.he.ts';
import { FakeChatServer } from './testing/fakeChatServer.ts';

const A1 = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';
const A2 = 'c1b2a3d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d';
const technicalFailure = { detail: { code: 'technical_failure' } };
const REDIRECT = 'אני כאן כדי לעזור במשימה הנוכחית. אשמח לענות על שאלות שקשורות אליה.';

function startServer(active: string[] = [A1]) {
  const server = new FakeChatServer(active);
  vi.stubGlobal('fetch', vi.fn(server.fetch));
  return server;
}

function panel(activityId = A1) {
  return (
    <AppThemeProvider>
      <ChatPanel activityId={activityId} />
    </AppThemeProvider>
  );
}

async function composer() {
  return (await screen.findByRole('textbox', {
    name: chatMessages.composerLabel,
  })) as HTMLTextAreaElement;
}

function button(name: string) {
  return screen.queryByRole('button', { name }) as HTMLButtonElement | null;
}

function shownTexts() {
  return screen
    .queryAllByRole('listitem')
    .map((item) => item.querySelector('[data-message-text]')?.textContent);
}

async function sendText(text: string) {
  const input = await composer();
  fireEvent.change(input, { target: { value: text } });
  fireEvent.click(screen.getByRole('button', { name: chatMessages.send }));
  return input;
}

/** Opens the confirmation and confirms it, then lets the history reload arrive. */
async function confirmDiscard() {
  fireEvent.click(button(chatMessages.discard) as HTMLButtonElement);
  await act(async () => {
    fireEvent.click(button(chatMessages.discardConfirmAction) as HTMLButtonElement);
  });
}

function historyReads() {
  return vi.mocked(fetch).mock.calls.filter(([, init]) => init?.method === 'GET').length;
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('ChatPanel Discard after a failure (F-5)', () => {
  it('asks for confirmation, and cancelling keeps the failed message and its Retry', async () => {
    const server = startServer();
    render(panel());
    const input = await sendText('שאלה');
    await act(() => server.sends[0].reply(503, technicalFailure));

    fireEvent.click(button(chatMessages.discard) as HTMLButtonElement);
    expect(screen.getByText(chatMessages.discardConfirm)).toBeTruthy();
    expect(document.activeElement).toBe(button(chatMessages.discardConfirmAction));
    expect(button(chatMessages.retry)).toBeNull();

    fireEvent.click(button(chatMessages.discardCancel) as HTMLButtonElement);
    expect(screen.getByText(chatMessages.sendFailed)).toBeTruthy();
    expect(document.activeElement).toBe(button(chatMessages.discard));
    expect(input.value).toBe('שאלה');

    fireEvent.click(button(chatMessages.retry) as HTMLButtonElement);
    expect(server.sends[1].body).toEqual(server.sends[0].body);
  });

  it('a send from the composer closes an open confirmation, so a second failure shows Retry', async () => {
    const server = startServer();
    render(panel());
    await sendText('שאלה');
    await act(() => server.sends[0].reply(503, technicalFailure));

    fireEvent.click(button(chatMessages.discard) as HTMLButtonElement);
    expect(screen.getByText(chatMessages.discardConfirm)).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: chatMessages.send }));
    expect(server.sends[1].body).toEqual(server.sends[0].body);
    await act(() => server.sends[1].reply(503, technicalFailure));

    expect(screen.getByText(chatMessages.sendFailed)).toBeTruthy();
    expect(button(chatMessages.retry)).not.toBeNull();
    expect(screen.queryByText(chatMessages.discardConfirm)).toBeNull();
    expect(button(chatMessages.discardConfirmAction)).toBeNull();
  });

  it('drops the key and text, reloads history once and never refills the composer or resends', async () => {
    const server = startServer();
    render(panel());
    const input = await sendText('שאלה');
    // The server stored the turn, but the client saw only a failure.
    server.sends[0].commit();
    await act(() => server.sends[0].reply(503, technicalFailure));
    const readsBefore = historyReads();

    await confirmDiscard();

    expect(historyReads()).toBe(readsBefore + 1);
    expect(shownTexts()).toEqual(['שאלה', 'תשובה מדומה 2']);
    expect(input.value).toBe('');
    expect(document.activeElement).toBe(input);
    expect(screen.queryByText(chatMessages.sendFailed)).toBeNull();
    expect(button(chatMessages.retry)).toBeNull();
    expect(server.sends).toHaveLength(1);

    // Typing the same text again is a new message with a new key (9.6).
    await sendText('שאלה');
    expect(server.sends[1].body.request_key).not.toBe(server.sends[0].body.request_key);
  });

  it('a turn that commits after the Discard appears once in a later history read', async () => {
    const server = startServer();
    const first = render(panel());
    const input = await composer();
    vi.useFakeTimers();
    fireEvent.change(input, { target: { value: 'שאלה' } });
    fireEvent.click(screen.getByRole('button', { name: chatMessages.send }));
    act(() => {
      vi.advanceTimersByTime(30_000);
    });
    vi.useRealTimers();
    expect(screen.getByText(chatMessages.sendFailed)).toBeTruthy();

    await confirmDiscard();
    expect(shownTexts()).toHaveLength(0);

    // The abandoned request commits late and its response arrives; neither is applied.
    await act(() => server.sends[0].respond());
    expect(shownTexts()).toHaveLength(0);
    expect(input.value).toBe('');

    first.unmount();
    render(panel());
    await composer();
    expect(shownTexts()).toEqual(['שאלה', 'תשובה מדומה 2']);
    expect(server.stored(A1)).toHaveLength(2);
    expect(server.sends).toHaveLength(1);
  });
});

function redirectTurn(content: string): ChatTurnResponse {
  return {
    participant_message: {
      interaction_id: `${A1}-1`,
      sequence: 1,
      sender: 'participant',
      content,
      created_at: '2027-01-05T10:00:00Z',
    },
    assistant_message: {
      interaction_id: `${A1}-2`,
      sequence: 2,
      sender: 'assistant',
      content: REDIRECT,
      created_at: '2027-01-05T10:00:01Z',
    },
  };
}

describe('ChatPanel Redirect Response (14.22)', () => {
  it('shows a redirect as an ordinary assistant message and keeps the input enabled', async () => {
    const server = startServer();
    const { container } = render(panel());
    const input = await sendText('מה מזג האוויר בפריז?');
    await act(() => server.sends[0].reply(200, redirectTurn('מה מזג האוויר בפריז?')));

    expect(shownTexts()).toEqual(['מה מזג האוויר בפריז?', REDIRECT]);
    const reply = screen.getAllByRole('listitem')[1];
    expect(within(reply).getByText(chatMessages.senderAssistant)).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
    expect(container.textContent).not.toContain(chatMessages.sendFailed);
    expect(container.textContent).not.toContain(chatMessages.unavailable);
    expect(input.readOnly).toBe(false);
    expect(button(chatMessages.send)?.disabled).toBe(false);
  });

  it('a redirect that arrives after chat became unavailable is discarded', async () => {
    const server = startServer();
    const { container, rerender } = render(panel());
    await sendText('מה מזג האוויר בפריז?');

    // The host moves on to an activity for which chat is refused.
    rerender(panel(A2));
    await screen.findByText(chatMessages.unavailable);
    await act(() => server.sends[0].reply(200, redirectTurn('מה מזג האוויר בפריז?')));

    expect(container.textContent).not.toContain(REDIRECT);
    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
    expect(screen.queryAllByRole('textbox')).toHaveLength(0);
    expect(screen.queryByText(chatMessages.label)).toBeNull();
  });
});
