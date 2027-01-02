// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppThemeProvider } from '../../shared/theme/index.ts';
import { ActivityPage } from './ActivityPage.tsx';
import type { ActivityPayload, SessionState } from './api/runtimeApi.ts';
import { storeCredential } from './credentialStore.ts';

const ACTIVITY_ID = '7d3f1c2a-0b4e-4a51-9c7e-2f8d6b1a3e90';
const NEXT_ID = '5b1e2c3d-4f5a-4b6c-8d7e-9f0a1b2c3d4e';
const MOCK_LABEL = 'תווית צ׳אט מדומה';

// Stands in for the `ChatPanel` export of `ai-interaction`, so the host logic is tested alone
// (`ChatHost.realPanel.test.tsx` mounts the real component). It records the props it gets,
// draws the one mock label, requests its history through the shared API layer on mount and
// shows a pending request that never ends.
const panel = vi.hoisted(() => ({
  mounts: [] as string[],
  unmounts: [] as string[],
  propNames: [] as string[],
}));

vi.mock('../ai-interaction/index.ts', async () => {
  const { useEffect } = await import('react');
  const { apiRequest } = await import('../../shared/api/index.ts');
  function StubChatPanel(props: { activityId: string }) {
    const { activityId } = props;
    const propNames = Object.keys(props).join(',');
    useEffect(() => {
      panel.mounts.push(activityId);
      panel.propNames.push(propNames);
      apiRequest('GET', `/ai-interaction/activities/${activityId}/messages`).catch(() => {});
      return () => {
        panel.unmounts.push(activityId);
      };
    }, [activityId, propNames]);
    return (
      <div data-panel={activityId}>
        <p>{MOCK_LABEL}</p>
        <span role="status">שולח…</span>
      </div>
    );
  }
  return { ChatPanel: StubChatPanel };
});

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

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** Chat requests stay pending; a submission is confirmed. */
function stubServer() {
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    void init;
    if (url.includes('/ai-interaction/')) {
      return new Promise<Response>(() => {});
    }
    if (url.endsWith('/submission')) {
      return Promise.resolve(
        jsonResponse(200, { submission_id: NEXT_ID, activity_id: ACTIVITY_ID }),
      );
    }
    return Promise.reject(new TypeError('unexpected request'));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function chatCalls(fetchMock: ReturnType<typeof stubServer>) {
  return fetchMock.mock.calls.filter(([url]) => url.includes('/ai-interaction/'));
}

function page(
  activity: ActivityPayload,
  activityState: SessionState['activity_state'],
  onConfirmed = vi.fn(),
) {
  return (
    <AppThemeProvider>
      <ActivityPage
        activity={activity}
        activityState={activityState}
        onConfirmed={onConfirmed}
        onSuperseded={vi.fn()}
        onReload={() => undefined}
      />
    </AppThemeProvider>
  );
}

function editor() {
  return screen.getByRole('textbox', { name: 'התשובה שלך' }) as HTMLTextAreaElement;
}

function submitButton() {
  return screen.getByRole('button', { name: 'הגשה' }) as HTMLButtonElement;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
  panel.mounts.length = 0;
  panel.unmounts.length = 0;
  panel.propNames.length = 0;
});

describe('ChatHost availability', () => {
  it.each<[string, Partial<ActivityPayload>, SessionState['activity_state']]>([
    ['Full V1 is off', { ai_access_allowed: undefined }, 'in_progress'],
    ['Full V1 is off and the field is null', { ai_access_allowed: null }, 'in_progress'],
    ['access is false', { ai_access_allowed: false }, 'in_progress'],
    ['the activity is not started', {}, 'not_started'],
    ['the activity is completed', {}, 'completed'],
    ['the activity state is unknown', {}, null],
  ])('renders nothing and makes no chat request when %s', (_, overrides, state) => {
    const fetchMock = stubServer();
    const { container } = render(page(payload(overrides), state));
    expect(container.querySelector('[data-chat-host]')).toBeNull();
    expect(screen.queryByText(MOCK_LABEL)).toBeNull();
    expect(screen.queryByRole('status')).toBeNull();
    expect(panel.mounts).toEqual([]);
    expect(chatCalls(fetchMock)).toHaveLength(0);
    expect(editor().disabled).toBe(false);
  });

  it('mounts the component with only the activity id and exactly one label when all three hold', () => {
    storeCredential('participant-credential');
    const fetchMock = stubServer();
    const { container } = render(page(payload(), 'in_progress'));
    expect(container.querySelectorAll('[data-chat-host]')).toHaveLength(1);
    expect(screen.getAllByText(MOCK_LABEL)).toHaveLength(1);
    expect(panel.mounts).toEqual([ACTIVITY_ID]);
    expect(panel.propNames).toEqual(['activityId']);
    const calls = chatCalls(fetchMock);
    expect(calls).toHaveLength(1);
    expect(calls[0][0]).toBe(`/api/v1/ai-interaction/activities/${ACTIVITY_ID}/messages`);
    // The credential reaches the component's request through the shared API layer only.
    expect(new Headers(calls[0][1]?.headers).get('Authorization')).toBe(
      'Bearer participant-credential',
    );
  });

  it('unmounts the component after the confirmation and makes no further chat request', async () => {
    const fetchMock = stubServer();
    const onConfirmed = vi.fn();
    const { container } = render(page(payload(), 'in_progress', onConfirmed));
    fireEvent.change(editor(), { target: { value: 'תשובה' } });
    fireEvent.click(submitButton());
    await vi.waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
    // The unmount happens in the render that follows the confirmation's state update.
    await vi.waitFor(() => expect(panel.unmounts).toEqual([ACTIVITY_ID]));
    expect(container.querySelector('[data-chat-host]')).toBeNull();
    expect(screen.queryByText(MOCK_LABEL)).toBeNull();
    expect(chatCalls(fetchMock)).toHaveLength(1);
  });

  it('shows only the current activity chat when the activity changes', () => {
    stubServer();
    const { container, rerender } = render(page(payload(), 'in_progress'));
    rerender(page(payload({ activity_id: NEXT_ID, position: 2 }), 'in_progress'));
    expect(panel.mounts).toEqual([ACTIVITY_ID, NEXT_ID]);
    expect(panel.unmounts).toEqual([ACTIVITY_ID]);
    const panels = container.querySelectorAll('[data-panel]');
    expect(panels).toHaveLength(1);
    expect(panels[0].getAttribute('data-panel')).toBe(NEXT_ID);
    expect(screen.getAllByText(MOCK_LABEL)).toHaveLength(1);
  });
});

describe('ChatHost independence from chat requests', () => {
  it('keeps the editor and submit usable while a chat request is pending', async () => {
    const fetchMock = stubServer();
    const onConfirmed = vi.fn();
    render(page(payload(), 'in_progress', onConfirmed));
    expect(screen.getByRole('status')).toBeTruthy();
    expect(editor().disabled).toBe(false);
    expect(submitButton().disabled).toBe(false);
    fireEvent.change(editor(), { target: { value: 'תשובה' } });
    expect(editor().value).toBe('תשובה');
    fireEvent.click(submitButton());
    await vi.waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith('/submission'))).toHaveLength(1);
  });

  it('keeps the editor and submit usable while a chat request of another tab is pending', async () => {
    const fetchMock = stubServer();
    const onConfirmed = vi.fn();
    // Runtime adds no cross-tab mechanism (Spec 04 R7): a request pending elsewhere and a
    // storage change from another tab leave this view unchanged.
    void fetch(`/api/v1/ai-interaction/activities/${ACTIVITY_ID}/messages`, { method: 'POST' });
    render(page(payload(), 'in_progress', onConfirmed));
    window.dispatchEvent(new StorageEvent('storage', { key: 'chat.pending', newValue: '1' }));
    expect(editor().disabled).toBe(false);
    expect(submitButton().disabled).toBe(false);
    fireEvent.change(editor(), { target: { value: 'תשובה' } });
    fireEvent.click(submitButton());
    await vi.waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
    // The other tab's request and this view's history request, nothing more.
    expect(chatCalls(fetchMock)).toHaveLength(2);
  });
});
