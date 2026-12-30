import { describe, expect, it } from 'vitest';
import { formatDurationMs, formatPreciseTime } from './formatTime.ts';

describe('formatPreciseTime', () => {
  it('states the zone and keeps every fractional digit of the original', () => {
    expect(formatPreciseTime('2027-01-05T10:36:05.000Z').text).toContain(
      '12:36:05.000 (שעון ישראל, UTC+2)',
    );
    expect(formatPreciseTime('2027-01-05T10:36:05.123456Z').text).toContain('12:36:05.123456');
  });

  it('follows summer time and keeps the exact UTC string', () => {
    const summer = formatPreciseTime('2027-07-05T10:36:05.5Z');
    expect(summer.text).toContain('13:36:05.5 (שעון ישראל, UTC+3)');
    expect(summer.utc).toBe('2027-07-05T10:36:05.5Z');
  });

  it('shows an unreadable value unchanged', () => {
    expect(formatPreciseTime('not a time')).toEqual({ text: 'not a time', utc: 'not a time' });
  });
});

describe('formatDurationMs', () => {
  it('gives the integer and a lossless equivalent', () => {
    expect(formatDurationMs(456500)).toEqual({ text: '456500', equivalent: '07:36.500' });
    expect(formatDurationMs(0)).toEqual({ text: '0', equivalent: '00:00.000' });
    expect(formatDurationMs(3_723_004)).toEqual({ text: '3723004', equivalent: '1:02:03.004' });
  });

  it('leaves a negative or fractional value unchanged and without an equivalent', () => {
    expect(formatDurationMs(-5)).toEqual({ text: '-5', equivalent: null });
    expect(formatDurationMs(1.5)).toEqual({ text: '1.5', equivalent: null });
  });
});
