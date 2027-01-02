import { describe, expect, it } from 'vitest';
import { researcherInputBorder, researcherTheme } from './researcherTheme.ts';
import { colors, theme } from './theme.ts';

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

describe('researcher theme', () => {
  it.each([colors.surface, colors.background])(
    'keeps the input boundary and the focus ring at 3:1 or more on %s',
    (ground) => {
      expect(contrast(researcherInputBorder, ground)).toBeGreaterThanOrEqual(3);
      expect(contrast(colors.accent, ground)).toBeGreaterThanOrEqual(3);
    },
  );

  it('keeps the chosen toggle text at 4.5:1 or more on its fill', () => {
    expect(contrast('#FFFFFF', colors.primary)).toBeGreaterThanOrEqual(4.5);
  });

  it('keeps the shared tokens, direction and light mode of the base theme', () => {
    expect(researcherTheme.direction).toBe('rtl');
    expect(researcherTheme.palette.mode).toBe('light');
    expect(researcherTheme.palette.primary.main).toBe(colors.primary);
    expect(researcherTheme.palette.background.default).toBe(colors.background);
    expect(researcherTheme.typography.fontFamily).toBe(theme.typography.fontFamily);
    expect(researcherTheme.typography.h1.fontSize).toBe(theme.typography.h1.fontSize);
  });

  it('leaves the shared theme unchanged', () => {
    expect(theme.components?.MuiTableCell).toBeUndefined();
    expect(theme.components?.MuiChip).toBeUndefined();
  });
});
