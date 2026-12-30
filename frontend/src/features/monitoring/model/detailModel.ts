import type { Label, Occurrence, TimedValue } from '../api/monitoringApi.ts';
import { activityTitle, nameUnavailableText } from '../messages.detail.he.ts';
import { formatDurationMs, formatPreciseTime } from './formatTime.ts';

/** A name label as text. An unavailable name is stated and never replaced by an identifier. */
export function labelText(label: Label | null | undefined): string | null {
  if (!label || label.status === 'not_applicable') {
    return null;
  }
  return label.status === 'available' && label.text ? label.text : nameUnavailableText;
}

export function occurrenceTitle(occurrence: Occurrence): string {
  return activityTitle(occurrence.position, labelText(occurrence.planned?.task.name));
}

const notStarted: ReadonlySet<Occurrence['status']> = new Set([
  'not_started',
  'start_not_established',
]);

/**
 * The occurrence in progress, else the highest-position started one, else the first planned one.
 * Occurrences are in plan order, so "first" is the first element.
 */
export function initialOccurrence(occurrences: readonly Occurrence[]): Occurrence | null {
  const inProgress = occurrences.find((occurrence) => occurrence.status === 'in_progress');
  if (inProgress) {
    return inProgress;
  }
  const started = occurrences.filter((occurrence) => !notStarted.has(occurrence.status));
  if (started.length > 0) {
    return started.reduce((best, current) =>
      (current.position ?? -1) >= (best.position ?? -1) ? current : best,
    );
  }
  return occurrences[0] ?? null;
}

export interface TimedValueView {
  key: string;
  field: TimedValue['field'];
  source: string;
  kind: 'time' | 'duration';
  /** The value as stored for a time, or the integer for a duration. Never rounded. */
  text: string;
  /** The exact UTC string of a time, or the lossless equivalent of a duration. */
  detail: string | null;
  zero: boolean;
  invalid: boolean;
}

function parseTime(value: TimedValue | undefined): number | null {
  if (!value || typeof value.value !== 'string') {
    return null;
  }
  const time = new Date(value.value).getTime();
  return Number.isNaN(time) ? null : time;
}

/**
 * Turns the stored values into display facts. A value the server flagged invalid, a negative
 * duration and an end before the start all keep their original value and get the marker.
 */
export function toTimedValueViews(values: readonly TimedValue[]): TimedValueView[] {
  const start = parseTime(values.find((value) => value.field === 'started_at'));
  return values.map((value, index) => {
    const key = `${value.field}-${value.source}-${index}`;
    if (value.unit === 'ms' && typeof value.value === 'number') {
      const duration = formatDurationMs(value.value);
      return {
        key,
        field: value.field,
        source: value.source,
        kind: 'duration',
        text: duration.text,
        detail: duration.equivalent,
        zero: value.value === 0,
        invalid: value.invalid || value.value < 0,
      };
    }
    const raw = String(value.value);
    const time = formatPreciseTime(raw);
    const end = value.field === 'ended_at' ? parseTime(value) : null;
    return {
      key,
      field: value.field,
      source: value.source,
      kind: 'time',
      text: time.text,
      detail: time.utc,
      zero: false,
      invalid: value.invalid || (start !== null && end !== null && end < start),
    };
  });
}
