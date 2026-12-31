// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ChatPanel } from './index.ts';
import { chatMessages } from './messages.he.ts';
import { FakeChatServer } from './testing/fakeChatServer.ts';

const ACTIVITY_ID = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';
const technicalFailure = { detail: { code: 'technical_failure' } };

function startServer() {
  const server = new FakeChatServer([ACTIVITY_ID]);
  vi.stubGlobal('fetch', vi.fn(server.fetch));
  return server;
}

function renderPanel() {
  return render(
    <AppThemeProvider>
      <ChatPanel activityId={ACTIVITY_ID} />
    </AppThemeProvider>,
  );
}

async function composer() {
  return (await screen.findByRole('textbox', {
    name: chatMessages.composerLabel,
  })) as HTMLTextAreaElement;
}

function retryButton() {
  return screen.queryByRole('button', { name: chatMessages.retry });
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

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('ChatPanel retry after a failure', () => {
  it('a technical failure offers Retry, which resends the same key and text (F-5, 14.11, 14.20)', async () => {
    const server = startServer();
    renderPanel();
    const input = await sendText('שאלה');
    await act(() => server.sends[0].reply(503, technicalFailure));

    expect(screen.getByText(chatMessages.sendFailed)).toBeTruthy();
    expect(input.value).toBe('שאלה');
    expect(shownTexts()).toHaveLength(0);

    fireEvent.click(retryButton() as HTMLButtonElement);
    expect(server.sends).toHaveLength(2);
    expect(server.sends[1].body).toEqual(server.sends[0].body);
    expect(screen.getByText(chatMessages.pending)).toBeTruthy();

    await act(() => server.sends[1].respond());
    expect(shownTexts()).toEqual(['שאלה', 'תשובה מדומה 2']);
    expect(retryButton()).toBeNull();
    expect(input.value).toBe('');
  });

  it('a 30-second timeout is an unknown outcome, and the retry shows the original turn once (F-1, F-5)', async () => {
    const server = startServer();
    renderPanel();
    const input = await composer();
    vi.useFakeTimers();
    fireEvent.change(input, { target: { value: 'שאלה' } });
    fireEvent.click(screen.getByRole('button', { name: chatMessages.send }));
    // The server stores the turn, but no response arrives within the timeout.
    server.sends[0].commit();
    act(() => {
      vi.advanceTimersByTime(30_000);
    });
    vi.useRealTimers();

    expect(screen.getByText(chatMessages.sendFailed)).toBeTruthy();
    expect(screen.queryByText(chatMessages.pending)).toBeNull();
    expect(input.readOnly).toBe(false);
    expect(server.sends[0].signal?.aborted).toBe(true);

    // The late response of the aborted request is not applied.
    await act(() => server.sends[0].respond());
    expect(shownTexts()).toHaveLength(0);
    expect(screen.getByText(chatMessages.sendFailed)).toBeTruthy();

    fireEvent.click(retryButton() as HTMLButtonElement);
    expect(server.sends[1].body).toEqual(server.sends[0].body);
    await act(() => server.sends[1].respond());

    expect(shownTexts()).toEqual(['שאלה', 'תשובה מדומה 2']);
    expect(server.stored(ACTIVITY_ID)).toHaveLength(2);
  });

  it('after a simulated refresh no Retry is offered and the stored turn shows once (F-5, 14.20)', async () => {
    const server = startServer();
    const first = renderPanel();
    await sendText('שאלה');
    server.sends[0].commit();
    await act(() => server.sends[0].reply(503, technicalFailure));
    expect(retryButton()).not.toBeNull();

    // A refresh drops the component memory, so the key and the text are gone.
    first.unmount();
    renderPanel();
    const input = await composer();

    expect(shownTexts()).toEqual(['שאלה', 'תשובה מדומה 2']);
    expect(retryButton()).toBeNull();
    expect(screen.queryByText(chatMessages.sendFailed)).toBeNull();
    expect(input.value).toBe('');
    expect(server.sends).toHaveLength(1);
  });
});
