import { describe, expect, it } from 'vitest';
import type { RosterRow } from '../api/monitoringApi.ts';
import {
  countDash,
  countDashLabel,
  noPathMarker,
  pathNameUnavailable,
  stateLabels,
} from '../messages.he.ts';
import { toRowView } from './rosterModel.ts';

function makeRow(overrides: Partial<RosterRow> = {}): RosterRow {
  return {
    participant_id: 'id-104',
    participant_code: '104104',
    path_id: 'path-a',
    path_name: { status: 'available', text: 'מסלול א׳' },
    state: { value: 'in_progress', missing_evidence: [], conflicts: [], possible_read_skew: false },
    count: { kind: 'fraction', confirmed: 3, planned: 4 },
    indicators: [],
    inputs: { roster: { status: 'current' }, progress: { status: 'current' } },
    ...overrides,
  } as RosterRow;
}

describe('toRowView', () => {
  it('maps the four primary fields', () => {
    const view = toRowView(makeRow());
    expect(view.code).toBe('104104');
    expect(view.path).toBe('מסלול א׳');
    expect(view.state.label).toBe(stateLabels.in_progress);
    expect(view.count.text).toBe('3 מתוך 4');
    expect(view.count.label).toBe('3 מתוך 4 פעילויות עם הגשה מאושרת');
    expect(view.indicators).toEqual([]);
  });

  it('never exposes the participant id as a label', () => {
    const view = toRowView(makeRow());
    const { key, ...shown } = view;
    expect(key).toBe('id-104');
    expect(JSON.stringify(shown)).not.toContain('id-104');
  });

  it('shows a dash with a text equivalent when unassigned', () => {
    const view = toRowView(makeRow({ count: { kind: 'dash' } }));
    expect(view.count).toEqual({ text: countDash, label: countDashLabel });
  });

  it('words submitted occurrences without a plan', () => {
    const view = toRowView(makeRow({ count: { kind: 'submitted_without_plan', submitted: 2 } }));
    expect(view.count.text).toBe('2 הוגשו ללא תוכנית');
    expect(view.count.label).toBe('2 הוגשו ללא תוכנית');
  });

  it('marks no path explicitly and states an unavailable name', () => {
    expect(
      toRowView(makeRow({ path_id: null, path_name: { status: 'not_applicable' } })).path,
    ).toBe(noPathMarker);
    expect(toRowView(makeRow({ path_name: { status: 'unavailable' } })).path).toBe(
      pathNameUnavailable,
    );
  });

  it('adds a read problem indicator for an unavailable input and keeps the technical failure', () => {
    const view = toRowView(
      makeRow({
        indicators: ['technical_failure'],
        inputs: { progress: { status: 'unavailable' } },
      }),
    );
    expect(view.indicators).toEqual(['read_problem', 'technical_failure']);
  });

  it('keeps only known missing-evidence codes and the server message class', () => {
    const view = toRowView(
      makeRow({
        state: {
          value: 'unknown',
          reason: 'progress_read_failed',
          missing_evidence: ['progress_completeness', 'internal_code'],
          conflicts: [],
          possible_read_skew: false,
          message_class: 'MC-8',
        },
      }),
    );
    expect(view.state.messageClass).toBe('MC-8');
    expect(view.state.missingEvidence).toHaveLength(1);
    expect(view.state.progressReadFailed).toBe(true);
  });
});
