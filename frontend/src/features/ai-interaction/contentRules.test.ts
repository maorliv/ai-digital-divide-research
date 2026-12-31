import { describe, expect, it } from 'vitest';
import { MAX_CONTENT_LENGTH, checkContent } from './contentRules.ts';

describe('checkContent', () => {
  it('rejects text that Python str.strip() would leave empty', () => {
    expect(checkContent('')).toBe('blank_content');
    expect(checkContent(' \t\n\u3000\u00a0\u0085\u001f')).toBe('blank_content');
  });

  it('accepts text that the server accepts', () => {
    // Python does not treat a zero-width space or a byte order mark as whitespace.
    expect(checkContent('\u200b')).toBeNull();
    expect(checkContent('\ufeff')).toBeNull();
    expect(checkContent('  שאלה  ')).toBeNull();
  });

  it('counts code points like the server, not UTF-16 units', () => {
    expect(checkContent('😀'.repeat(MAX_CONTENT_LENGTH))).toBeNull();
    expect(checkContent('a'.repeat(MAX_CONTENT_LENGTH + 1))).toBe('too_long');
  });
});
