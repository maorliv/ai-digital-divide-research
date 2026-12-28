// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../shared/api/index.ts';
import { reasonMessages } from '../../../shared/messages/reasonMessages.he.ts';
import * as api from '../api/participantsApi.ts';
import type { AssignmentPreview, ParticipantState } from '../api/participantsApi.ts';
import { busyPreviewMessage, currentPathLabel, retryLabel } from '../messages.he.ts';
import { PathChoicePicker } from './PathChoicePicker.tsx';
import { useAssignmentPreview } from './useAssignmentPreview.ts';

vi.mock('../api/participantsApi.ts');

const NOW = '2026-01-01T00:00:00Z';

function preview(): AssignmentPreview {
  return {
    experiment_id: 'e1',
    frozen: false,
    confirmation: 'c1',
    // Deliberately not ordered by fill level, so a re-sort by counts would show.
    paths: [
      { path_id: 'p1', path_name: 'מסלול ריק', assignable: true, issues: [] },
      {
        path_id: 'p2',
        path_name: 'מסלול חסר',
        assignable: false,
        issues: [
          { code: 'PATH_HAS_NO_ACTIVITIES' },
          { code: 'ACTIVITY_CONDITION_NOT_SELECTED', position: 2 },
        ],
      },
      { path_id: 'p3', path_name: 'מסלול מלא', assignable: true, issues: [] },
    ],
  };
}

function participant(id: string, path: string | null, status: ParticipantState['status']) {
  return {
    participant_id: id,
    code: id,
    status,
    assigned_path_id: path,
    created_at: NOW,
    assigned_at: null,
  } satisfies ParticipantState;
}

const roster = [
  participant('a', 'p3', 'locked'),
  participant('b', 'p3', 'assigned'),
  participant('c', 'p3', 'assigned'),
  participant('d', 'p1', 'assigned'),
  participant('e', null, 'unassigned'),
];

function Harness({
  currentPathId,
  onSelectionChange,
}: {
  currentPathId: string | null;
  onSelectionChange?: (pathId: string | null) => void;
}) {
  const { state, reload } = useAssignmentPreview('e1');
  const [selected, setSelected] = useState<string | null>(null);
  return (
    <PathChoicePicker
      state={state}
      reload={reload}
      participants={roster}
      currentPathId={currentPathId}
      selectedPathId={selected}
      onSelect={(pathId) => {
        setSelected(pathId);
        onSelectionChange?.(pathId);
      }}
    />
  );
}

function renderPicker(currentPathId: string | null = null) {
  return render(<Harness currentPathId={currentPathId} />);
}

beforeEach(() => {
  vi.mocked(api.readAssignmentPreview).mockResolvedValue(preview());
});
afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe('PathChoicePicker', () => {
  it('preselects nothing and shows no recommended label', async () => {
    renderPicker();
    const radios = await screen.findAllByRole('radio');
    expect(radios).toHaveLength(3);
    expect(radios.some((radio) => (radio as HTMLInputElement).checked)).toBe(false);
    expect(document.body.textContent).not.toMatch(/מומלץ|מומלצת|מומלצים/);
  });

  it('keeps the preview order whatever the counts are', async () => {
    renderPicker();
    const radios = await screen.findAllByRole('radio');
    expect(radios.map((radio) => (radio as HTMLInputElement).value)).toEqual(['p1', 'p2', 'p3']);
  });

  it('disables a path that is not assignable and writes every reason as text', async () => {
    renderPicker();
    const radios = (await screen.findAllByRole('radio')) as HTMLInputElement[];
    expect(radios[1]?.disabled).toBe(true);
    expect(radios[0]?.disabled).toBe(false);
    expect(radios[2]?.disabled).toBe(false);
    expect(screen.getByText(reasonMessages.PATH_HAS_NO_ACTIVITIES!)).toBeTruthy();
    expect(
      screen.getByText(`פעילות 2: ${reasonMessages.ACTIVITY_CONDITION_NOT_SELECTED!}`),
    ).toBeTruthy();
  });

  it('shows the participant and locked counts of each path from the roster', async () => {
    renderPicker();
    await screen.findAllByRole('radio');
    expect(screen.getByText('3 משתתפים במסלול, מהם 1 נעולים')).toBeTruthy();
    expect(screen.getByText('1 משתתפים במסלול, מהם 0 נעולים')).toBeTruthy();
    expect(screen.getByText('0 משתתפים במסלול, מהם 0 נעולים')).toBeTruthy();
  });

  it('marks the current path', async () => {
    renderPicker('p3');
    await screen.findAllByRole('radio');
    expect(screen.getByText(`מסלול מלא (${currentPathLabel})`)).toBeTruthy();
    expect(screen.queryByText(`מסלול ריק (${currentPathLabel})`)).toBeNull();
  });

  it('shows a retry message with no choices or issues when the preview is busy', async () => {
    vi.mocked(api.readAssignmentPreview).mockRejectedValue(
      new ApiError({ kind: 'http', status: 409, detail: { code: 'EXPERIMENT_BUSY' } }),
    );
    renderPicker();
    expect(await screen.findByText(busyPreviewMessage)).toBeTruthy();
    expect(screen.queryAllByRole('radio')).toHaveLength(0);
    expect(document.body.textContent).not.toContain(reasonMessages.PATH_HAS_NO_ACTIVITIES);
    expect(api.assignPath).not.toHaveBeenCalled();
  });

  it('drops the older preview while a retry is busy and shows the new one on success', async () => {
    vi.mocked(api.readAssignmentPreview)
      .mockRejectedValueOnce(
        new ApiError({ kind: 'http', status: 409, detail: { code: 'EXPERIMENT_BUSY' } }),
      )
      .mockResolvedValueOnce(preview());
    renderPicker();
    fireEvent.click(await screen.findByRole('button', { name: retryLabel }));
    await waitFor(() => expect(screen.getAllByRole('radio')).toHaveLength(3));
    expect(api.readAssignmentPreview).toHaveBeenCalledTimes(2);
  });

  it('selects an assignable path and reports it', async () => {
    const onSelectionChange = vi.fn();
    render(<Harness currentPathId={null} onSelectionChange={onSelectionChange} />);
    fireEvent.click((await screen.findAllByRole('radio'))[0]!);
    expect((screen.getAllByRole('radio')[0] as HTMLInputElement).checked).toBe(true);
    expect(onSelectionChange).toHaveBeenCalledWith('p1');
  });
});
