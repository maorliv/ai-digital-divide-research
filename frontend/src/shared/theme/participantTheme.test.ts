import { describe, expect, it } from 'vitest';
import { colors } from './theme.ts';
import { participantInputBorder, participantTheme } from './participantTheme.ts';

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16) / 255);
  const [r, g, b] = channels.map((value) =>
    value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG 2.x contrast ratio of two opaque colors. */
function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

describe('participant theme', () => {
  it.each([colors.surface, colors.background])(
    'keeps the input boundary and the focus ring at 3:1 or more on %s',
    (ground) => {
      expect(contrast(participantInputBorder, ground)).toBeGreaterThanOrEqual(3);
      expect(contrast(colors.accent, ground)).toBeGreaterThanOrEqual(3);
    },
  );

  it('keeps the shared tokens, direction and light mode of the base theme', () => {
    expect(participantTheme.direction).toBe('rtl');
    expect(participantTheme.palette.mode).toBe('light');
    expect(participantTheme.palette.primary.main).toBe(colors.primary);
    expect(participantTheme.palette.background.default).toBe(colors.background);
    expect(participantTheme.typography.taskInstructions.fontSize).toBe('1.125rem');
  });
});
