// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ChatPanel } from './index.ts';
import { chatMessages } from './messages.he.ts';

const ACTIVITY_ID = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';
const RAW = 'שורה ראשונה\nשורה שנייה <b>לא מודגש</b> **לא Markdown**';

function stubHistory(messages: unknown[]) {
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    void url;
    void init;
    return Promise.resolve(
      new Response(JSON.stringify({ messages }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderPanel() {
  return render(
    <AppThemeProvider>
      <ChatPanel activityId={ACTIVITY_ID} />
    </AppThemeProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('ChatPanel history', () => {
  it('loads the conversation of its activity and renders it in sequence order', async () => {
    const fetchMock = stubHistory([
      {
        interaction_id: 'i2',
        sequence: 2,
        sender: 'assistant',
        content: 'תשובה',
        created_at: '2027-01-05T10:00:01Z',
      },
      {
        interaction_id: 'i1',
        sequence: 1,
        sender: 'participant',
        content: 'שאלה',
        created_at: '2027-01-05T10:00:00Z',
      },
    ]);
    renderPanel();
    const items = await screen.findAllByRole('listitem');
    expect(fetchMock.mock.calls[0][0]).toBe(
      `/api/v1/ai-interaction/activities/${ACTIVITY_ID}/messages`,
    );
    expect(fetchMock.mock.calls[0][1]?.method).toBe('GET');
    expect(items.map((item) => item.textContent)).toEqual([
      `${chatMessages.senderParticipant}שאלה`,
      `${chatMessages.senderAssistant}תשובה`,
    ]);
    expect(screen.getByRole('region', { name: chatMessages.label })).toBeTruthy();
  });

  it('shows the empty notice for an empty conversation', async () => {
    stubHistory([]);
    renderPanel();
    expect(await screen.findByText(chatMessages.empty)).toBeTruthy();
  });

  it('renders message text literally with line breaks preserved (F-7)', async () => {
    stubHistory([
      {
        interaction_id: 'i1',
        sequence: 1,
        sender: 'assistant',
        content: RAW,
        created_at: '2027-01-05T10:00:00Z',
      },
    ]);
    const { container } = renderPanel();
    await screen.findByRole('listitem');
    const text = container.querySelector('[data-message-text]') as HTMLElement;
    expect(text.textContent).toBe(RAW);
    expect(text.querySelector('b')).toBeNull();
    expect(getComputedStyle(text).whiteSpace).toBe('pre-wrap');
  });
});
