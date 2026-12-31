const formatter = new Intl.DateTimeFormat('he-IL', {
  timeZone: 'Asia/Jerusalem',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
});

const offsetFormatter = new Intl.DateTimeFormat('en-US', {
  timeZone: 'Asia/Jerusalem',
  timeZoneName: 'shortOffset',
});

/** Formats a server timestamp in Israel time. An unreadable value is shown unchanged, never replaced. */
export function formatReadTime(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : formatter.format(date);
}

/** "UTC+2" or "UTC+3", whichever applies at that instant. */
function israelOffset(date: Date): string {
  const part = offsetFormatter.formatToParts(date).find((p) => p.type === 'timeZoneName')?.value;
  return part ? part.replace('GMT', 'UTC') : 'UTC';
}

// A JavaScript Date keeps milliseconds only, so the fractional digits are read from the string.
const fractionPattern = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)/;

/**
 * Formats a stored timestamp with its explicit time zone and every fractional digit the server
 * sent. `utc` is the original string, unchanged. An unreadable value is returned as it came.
 */
export function formatPreciseTime(value: string): { text: string; utc: string } {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return { text: value, utc: value };
  }
  const fraction = fractionPattern.exec(value)?.[1] ?? '';
  return {
    text: `${formatter.format(date)}${fraction} (שעון ישראל, ${israelOffset(date)})`,
    utc: value,
  };
}

function pad(value: number, length = 2): string {
  return String(value).padStart(length, '0');
}

/**
 * The integer first, then a lossless equivalent such as "07:36.500". The equivalent is formatting
 * and never rounding, so a negative or fractional value gets none and is shown unchanged.
 */
export function formatDurationMs(ms: number): { text: string; equivalent: string | null } {
  if (!Number.isInteger(ms) || ms < 0) {
    return { text: String(ms), equivalent: null };
  }
  const hours = Math.floor(ms / 3_600_000);
  const minutes = Math.floor((ms % 3_600_000) / 60_000);
  const seconds = Math.floor((ms % 60_000) / 1000);
  const millis = ms % 1000;
  const clock = `${pad(minutes)}:${pad(seconds)}.${pad(millis, 3)}`;
  return { text: String(ms), equivalent: hours > 0 ? `${hours}:${clock}` : clock };
}
