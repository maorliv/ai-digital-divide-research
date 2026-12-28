// @vitest-environment jsdom
import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { reasonMessages } from '../../shared/messages/reasonMessages.he.ts';
import { PathValidationReport } from './PathValidationReport.tsx';

afterEach(cleanup);

const CODES = [
  'PATH_HAS_NO_ACTIVITIES',
  'REFERENCE_INVALID',
  'ACTIVITY_VARIANT_NOT_SELECTED',
  'ACTIVITY_CONDITION_NOT_SELECTED',
  'VARIANT_CONTENT_INCOMPLETE',
];

describe('path validation report', () => {
  it('has a Hebrew message for every reason code', () => {
    for (const code of CODES) {
      expect(reasonMessages[code]).toBeTruthy();
    }
  });

  it('lists every issue with its activity position', () => {
    render(
      <PathValidationReport
        unsaved={false}
        issues={[
          { code: 'ACTIVITY_VARIANT_NOT_SELECTED', position: 1 },
          { code: 'ACTIVITY_CONDITION_NOT_SELECTED', position: 1 },
          { code: 'VARIANT_CONTENT_INCOMPLETE', position: 3 },
          { code: 'PATH_HAS_NO_ACTIVITIES' },
        ]}
      />,
    );
    const items = within(screen.getByRole('list')).getAllByRole('listitem');
    expect(items).toHaveLength(4);
    expect(items[0].textContent).toContain('1');
    expect(items[2].textContent).toContain('3');
  });

  it('shows no issue list for a saved path without issues', () => {
    render(<PathValidationReport unsaved={false} issues={[]} />);
    expect(screen.queryByRole('list')).toBeNull();
    expect(screen.queryByRole('status')).toBeNull();
  });

  it('says it shows the last save while the form has unsaved changes', () => {
    render(<PathValidationReport unsaved issues={[]} />);
    expect(screen.getByRole('status')).toBeTruthy();
  });
});
