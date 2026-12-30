import type { MessageClass, RosterRow } from '../api/monitoringApi.ts';
import type { EarlierState } from './earlierStates.ts';
import {
  countDash,
  countDashLabel,
  countUnknownLabel,
  countUnknownText,
  fractionLabel,
  fractionText,
  missingEvidenceLabels,
  noPathMarker,
  pathNameUnavailable,
  progressReadFailedReason,
  stateLabels,
  submittedWithoutPlanText,
} from '../messages.he.ts';

export type RowIndicator = 'read_problem' | 'technical_failure' | 'stale';

export interface RosterRowView {
  /** Opaque route key. It is never shown as a label. */
  key: string;
  code: string;
  path: string;
  state: {
    value: Row['state']['value'];
    label: string;
    /** The class of the server's message about this state, when it sent one. */
    messageClass: MessageClass | null;
    /** Hebrew names of the missing evidence. Unlisted codes are left out. */
    missingEvidence: string[];
    progressReadFailed: boolean;
    /** The last state read before a failed progress read, as an earlier fact and never as the current state. */
    earlier: { label: string; readMarker: string } | null;
  };
  count: { text: string; label: string };
  indicators: RowIndicator[];
}

type Row = RosterRow;

/** The path column: the name, an explicit marker for no path, or a statement that the name is unavailable. */
export function pathText(row: Row): string {
  if (row.path_id === null || row.path_name.status === 'not_applicable') {
    return noPathMarker;
  }
  return row.path_name.status === 'available' && row.path_name.text
    ? row.path_name.text
    : pathNameUnavailable;
}

export function countText(count: Row['count']): { text: string; label: string } {
  switch (count.kind) {
    case 'fraction':
      if (count.confirmed !== null && count.confirmed !== undefined && count.planned) {
        return {
          text: fractionText(count.confirmed, count.planned),
          label: fractionLabel(count.confirmed, count.planned),
        };
      }
      return { text: countUnknownText, label: countUnknownLabel };
    case 'submitted_without_plan': {
      const text = submittedWithoutPlanText(count.submitted ?? 0);
      return { text, label: text };
    }
    case 'dash':
      return { text: countDash, label: countDashLabel };
    default:
      return { text: countUnknownText, label: countUnknownLabel };
  }
}

/** Indicators sit beside the four fields. A row with any unavailable input shows a read problem. */
export function rowIndicators(row: Row, stale = false): RowIndicator[] {
  const indicators: RowIndicator[] = [];
  const inputUnavailable = Object.values(row.inputs).some(
    (input) => input.status === 'unavailable',
  );
  if (row.indicators.includes('read_problem') || inputUnavailable) {
    indicators.push('read_problem');
  }
  if (row.indicators.includes('technical_failure')) {
    indicators.push('technical_failure');
  }
  if (stale) {
    indicators.push('stale');
  }
  return indicators;
}

/** The four primary fields of one row plus its indicators. Nothing else reaches the list. */
export function toRowView(
  row: Row,
  options: { earlier?: EarlierState; stale?: boolean } = {},
): RosterRowView {
  const progressReadFailed = row.state.reason === progressReadFailedReason;
  return {
    key: row.participant_id,
    code: row.participant_code,
    path: pathText(row),
    state: {
      value: row.state.value,
      label: stateLabels[row.state.value],
      messageClass: row.state.message_class ?? null,
      missingEvidence: row.state.missing_evidence.flatMap((code) =>
        missingEvidenceLabels[code] ? [missingEvidenceLabels[code]] : [],
      ),
      progressReadFailed,
      earlier:
        progressReadFailed && options.earlier
          ? { label: stateLabels[options.earlier.state], readMarker: options.earlier.readMarker }
          : null,
    },
    count: countText(row.count),
    indicators: rowIndicators(row, options.stale),
  };
}
