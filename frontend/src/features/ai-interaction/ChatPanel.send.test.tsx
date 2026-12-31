// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ChatPanel } from './index.ts';
import { chatMessages } from './messages.he.ts';
import { FakeChatServer } from './testing/fakeChatServer.ts';

const ACTIVITY_ID = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';

function startServer() {
  const server = new FakeChatServer([ACTIVITY_ID]);
  vi.stubGlobal('fetch', vi.fn(server.fetch));
  return server;
}

async function composer() {
  return (await screen.findByRole('textbox', {
    name: chatMessages.composerLabel,
  })) as HTMLTextAreaElement;
}

function sendButton() {
  return screen.getByRole('button', { name: chatMessages.send }) as HTMLButtonElement;
}

function type(input: HTMLTextAreaElement, text: string) {
  fireEvent.change(input, { target: { value: text } });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('ChatPanel sending', () => {
  it('shows a pending state and no sent message until the server confirms (14.5, 14.6)', async () => {
    const server = startServer();
    render(
      <AppThemeProvider>
        <ChatPanel activityId={ACTIVITY_ID} />
      </AppThemeProvider>,
    );
    const input = await composer();
    type(input, 'שאלה');
    fireEvent.click(sendButton());

    expect(screen.getByText(chatMessages.pending)).toBeTruthy();
    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
    expect(input.readOnly).toBe(true);
    expect(input.value).toBe('שאלה');
    expect(sendButton().disabled).toBe(true);
    expect(server.sends).toHaveLength(1);
    expect(server.sends[0].body).toEqual({ request_key: expect.any(String), content: 'שאלה' });

    await act(() => server.sends[0].respond());

    expect(screen.queryByText(chatMessages.pending)).toBeNull();
    const items = screen.getAllByRole('listitem');
    expect(items.map((item) => item.querySelector('[data-message-text]')?.textContent)).toEqual([
      'שאלה',
      'תשובה מדומה 2',
    ]);
    expect(input.value).toBe('');
    expect(input.readOnly).toBe(false);
  });

  it('a blank message is rejected before sending, keeps the text and shows no sent message (F-3)', async () => {
    const server = startServer();
    render(
      <AppThemeProvider>
        <ChatPanel activityId={ACTIVITY_ID} />
      </AppThemeProvider>,
    );
    const input = await composer();
    type(input, ' \n\u3000');
    fireEvent.click(sendButton());

    expect(screen.getByText(chatMessages.blankContent)).toBeTruthy();
    expect(server.sends).toHaveLength(0);
    expect(input.value).toBe(' \n\u3000');
    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
  });

  it('a server validation error keeps the text, and the corrected text is a new message (F-3)', async () => {
    const server = startServer();
    render(
      <AppThemeProvider>
        <ChatPanel activityId={ACTIVITY_ID} />
      </AppThemeProvider>,
    );
    const input = await composer();
    type(input, 'שאלה');
    fireEvent.click(sendButton());
    await act(() =>
      server.sends[0].reply(422, {
        detail: [{ loc: ['body', 'content'], msg: 'String too long', type: 'string_too_long' }],
      }),
    );

    expect(screen.getByText(chatMessages.tooLong)).toBeTruthy();
    expect(input.value).toBe('שאלה');
    expect(input.readOnly).toBe(false);
    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
    expect(server.stored(ACTIVITY_ID)).toHaveLength(0);

    type(input, 'שאלה מתוקנת');
    expect(screen.queryByText(chatMessages.tooLong)).toBeNull();
    fireEvent.click(sendButton());
    await act(() => server.sends[1].respond());

    expect(server.sends[1].body.content).toBe('שאלה מתוקנת');
    expect(server.sends[1].body.request_key).not.toBe(server.sends[0].body.request_key);
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
  });

  it('a pending request does not disable the Runtime editor or the submit control (F-6)', async () => {
    const server = startServer();
    const submit = vi.fn();
    function FakeRuntimeView() {
      const [answer, setAnswer] = useState('');
      return (
        <AppThemeProvider>
          <label>
            תשובה למשימה
            <textarea value={answer} onChange={(event) => setAnswer(event.target.value)} />
          </label>
          <button type="button" onClick={submit}>
            הגשה
          </button>
          <ChatPanel activityId={ACTIVITY_ID} />
        </AppThemeProvider>
      );
    }
    render(<FakeRuntimeView />);
    const input = await composer();
    type(input, 'שאלה');
    fireEvent.click(sendButton());
    expect(screen.getByText(chatMessages.pending)).toBeTruthy();

    const editor = screen.getByRole('textbox', { name: 'תשובה למשימה' }) as HTMLTextAreaElement;
    const submitButton = screen.getByRole('button', { name: 'הגשה' }) as HTMLButtonElement;
    expect(editor.disabled || editor.readOnly).toBe(false);
    expect(submitButton.disabled).toBe(false);
    type(editor, 'טיוטת תשובה');
    expect(editor.value).toBe('טיוטת תשובה');
    fireEvent.click(submitButton);
    // The submission ran at once, while the chat request is still pending.
    expect(submit).toHaveBeenCalledTimes(1);
    expect(screen.getByText(chatMessages.pending)).toBeTruthy();

    await act(() => server.sends[0].respond());
    expect(editor.value).toBe('טיוטת תשובה');
  });
});
