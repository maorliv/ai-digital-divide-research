// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  getOrCreateSubmissionKey,
  readSubmissionKey,
  removeSubmissionKey,
} from './submissionKeys.ts';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

afterEach(() => {
  sessionStorage.clear();
  localStorage.clear();
  vi.resetModules();
});

describe('submission key helper', () => {
  it('creates one random UUID per activity at the first press and returns it afterwards', () => {
    const first = getOrCreateSubmissionKey('a1');
    expect(first).toMatch(UUID);
    expect(getOrCreateSubmissionKey('a1')).toBe(first);
    const other = getOrCreateSubmissionKey('a2');
    expect(other).toMatch(UUID);
    expect(other).not.toBe(first);
  });

  it('creates nothing before the first press', () => {
    expect(readSubmissionKey('a1')).toBeNull();
    expect(sessionStorage.length).toBe(0);
  });

  it('reuses the stored key after a reload of the tab', async () => {
    const key = getOrCreateSubmissionKey('a1');
    vi.resetModules();
    const reloaded = await import('./submissionKeys.ts');
    expect(reloaded.getOrCreateSubmissionKey('a1')).toBe(key);
  });

  it('removes only the key of the given activity', () => {
    getOrCreateSubmissionKey('a1');
    const kept = getOrCreateSubmissionKey('a2');
    removeSubmissionKey('a1');
    expect(readSubmissionKey('a1')).toBeNull();
    expect(readSubmissionKey('a2')).toBe(kept);
    expect(getOrCreateSubmissionKey('a1')).not.toBe(kept);
  });

  it('keeps the key in sessionStorage only', () => {
    getOrCreateSubmissionKey('a1');
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(1);
  });
});
