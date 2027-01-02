// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ChatPanel } from './index.ts';
import { chatMessages } from './messages.he.ts';
import { FakeChatServer } from './testing/fakeChatServer.ts';

const ACTIVITY_ID = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';

function renderPanel() {
  const server = new FakeChatServer([ACTIVITY_ID]);
  vi.stubGlobal('fetch', vi.fn(server.fetch));
  render(
    <AppThemeProvider>
      <ChatPanel activityId={ACTIVITY_ID} />
    </AppThemeProvider>,
  );
  return server;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('ChatPanel accessibility', () => {
  it('shows the history wait as one visible status outside the conversation log', () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>(() => {})),
    );
    render(
      <AppThemeProvider>
        <ChatPanel activityId={ACTIVITY_ID} />
      </AppThemeProvider>,
    );
    expect(screen.getByRole('status').textContent).toBe(chatMessages.loading);
    expect(screen.queryByRole('progressbar')).toBeNull();
    expect(screen.queryByRole('log')).toBeNull();
  });

  it('names the log after the chat, makes it keyboard scrollable and keeps waits out of it', async () => {
    const server = renderPanel();
    const input = (await screen.findByRole('textbox', {
      name: chatMessages.composerLabel,
    })) as HTMLTextAreaElement;
    const log = screen.getByRole('log', { name: chatMessages.label });
    expect(log.getAttribute('tabindex')).toBe('0');
    expect(log.getAttribute('aria-live')).toBe('polite');

    fireEvent.change(input, { target: { value: 'שאלה' } });
    fireEvent.click(screen.getByRole('button', { name: chatMessages.send }));
    // The pending wait is a status of its own, never part of the live conversation.
    expect(within(screen.getByRole('status')).getByText(chatMessages.pending)).toBeTruthy();
    expect(log.textContent).not.toContain(chatMessages.pending);

    await act(() => server.sends[0].respond());
    expect(within(log).getAllByRole('listitem')).toHaveLength(2);
    expect(screen.getByRole('status').textContent).toBe('');
  });

  it('keeps a failed send and its buttons out of the live log', async () => {
    const server = renderPanel();
    const input = (await screen.findByRole('textbox', {
      name: chatMessages.composerLabel,
    })) as HTMLTextAreaElement;
    fireEvent.change(input, { target: { value: 'שאלה' } });
    fireEvent.click(screen.getByRole('button', { name: chatMessages.send }));
    await act(() => server.sends[0].reply(503, { detail: { code: 'mock_unavailable' } }));
    const log = screen.getByRole('log');
    expect(screen.getByText(chatMessages.sendFailed)).toBeTruthy();
    expect(log.textContent).not.toContain(chatMessages.sendFailed);
    expect(within(log).queryAllByRole('button')).toHaveLength(0);
  });
});
