import { describe, expect, it } from 'vitest';
import type { ParticipantState, ParticipantStatus } from './api/participantsApi.ts';
import { lockedRowText, lockNote, statusLabels } from './messages.he.ts';
import { countParticipants, filterRoster } from './rosterModel.ts';

function participant(code: string, status: ParticipantStatus, pathId: string | null) {
  return {
    participant_id: `id-${code}`,
    code,
    status,
    assigned_path_id: pathId,
    created_at: '2026-01-01T00:00:00Z',
    assigned_at: null,
  } satisfies ParticipantState;
}

const roster = [
  participant('300000', 'locked', 'p1'),
  participant('100000', 'unassigned', null),
  participant('200000', 'assigned', 'p2'),
  participant('400000', 'assigned', 'p1'),
];

describe('status mapping', () => {
  it('has a text for every status', () => {
    for (const status of ['unassigned', 'assigned', 'locked'] as const) {
      expect(statusLabels[status].length).toBeGreaterThan(0);
    }
  });

  it('never describes a locked participant as started or in progress', () => {
    const texts = [statusLabels.locked, lockedRowText, ...Object.values(statusLabels)];
    for (const text of texts) {
      expect(text).not.toMatch(/התחיל|בתהליך|בביצוע|פעיל/);
    }
    // The note denies the start explicitly, so it may name the word only in a negation.
    expect(lockNote).toContain('אינה מראה');
  });
});

describe('countParticipants', () => {
  it('counts the whole experiment', () => {
    expect(countParticipants(roster)).toEqual({ all: 4, unassigned: 1, assigned: 2, locked: 1 });
  });

  it('is not affected by a filter', () => {
    const filtered = filterRoster(roster, { status: 'locked' });
    expect(filtered).toHaveLength(1);
    expect(countParticipants(roster).all).toBe(4);
  });
});

describe('filterRoster', () => {
  it('keeps the server order', () => {
    expect(filterRoster(roster, {}).map((p) => p.code)).toEqual([
      '300000',
      '100000',
      '200000',
      '400000',
    ]);
    expect(filterRoster(roster, { path: 'p1' }).map((p) => p.code)).toEqual(['300000', '400000']);
  });

  it('filters participants without a path', () => {
    expect(filterRoster(roster, { path: 'none' }).map((p) => p.code)).toEqual(['100000']);
  });

  it('searches a substring of the code and trims the text', () => {
    expect(filterRoster(roster, { search: ' 00000' }).map((p) => p.code)).toHaveLength(4);
    expect(filterRoster(roster, { search: '2000' }).map((p) => p.code)).toEqual(['200000']);
    expect(filterRoster(roster, { search: '   ' })).toHaveLength(4);
  });

  it('combines status, path and search', () => {
    expect(
      filterRoster(roster, { status: 'assigned', path: 'p1', search: '4' }).map((p) => p.code),
    ).toEqual(['400000']);
    expect(filterRoster(roster, { status: 'locked', path: 'p2' })).toEqual([]);
  });
});
