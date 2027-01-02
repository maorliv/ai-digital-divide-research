// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { LoadingStatus } from './LoadingStatus.tsx';

afterEach(cleanup);

describe('LoadingStatus', () => {
  it('announces the wait once, with the visible text only', () => {
    render(<LoadingStatus label="טוען…" />);
    expect(screen.getByRole('status').textContent).toBe('טוען…');
    // The spinner is hidden from assistive technology, so the wait is not read twice.
    expect(screen.queryByRole('progressbar')).toBeNull();
  });
});
