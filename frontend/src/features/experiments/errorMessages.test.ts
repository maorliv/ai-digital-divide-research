import { describe, expect, it } from 'vitest';
import { ApiError } from '../../shared/api/index.ts';
import {
  experimentCodeMessages,
  getExperimentErrorMessage,
  getFieldErrors,
  isFrozenError,
} from './errorMessages.ts';

// The closed set of codes in backend/app/modules/experiments/errors.py.
const closedSetCodes = [
  'EXPERIMENT_FROZEN',
  'EDIT_CONFLICT',
  'EXPERIMENT_BUSY',
  'EXPERIMENT_NOT_FOUND',
  'TASK_NOT_FOUND',
  'PATH_NOT_FOUND',
  'TASK_VARIANT_NOT_FOUND',
];

function httpError(status: number, detail: unknown): ApiError {
  return new ApiError({ kind: 'http', status, detail });
}

describe('experiment error messages', () => {
  it('maps every code of the closed set to its own Hebrew message', () => {
    expect(Object.keys(experimentCodeMessages).sort()).toEqual([...closedSetCodes].sort());
    for (const code of closedSetCodes) {
      const message = getExperimentErrorMessage(httpError(409, { code }));
      expect(message).toBe(experimentCodeMessages[code]);
      expect(message).toMatch(/[\u0590-\u05FF]/);
    }
  });

  it('states that a frozen experiment is read-only', () => {
    const error = httpError(409, { code: 'EXPERIMENT_FROZEN' });
    expect(isFrozenError(error)).toBe(true);
    expect(getExperimentErrorMessage(error)).toContain('קריאה בלבד');
    expect(isFrozenError(httpError(409, { code: 'EDIT_CONFLICT' }))).toBe(false);
  });

  it('names the rejected field of a 422 with a nested location', () => {
    const error = httpError(422, [
      { loc: ['body', 'content', 'source_materials'], msg: 'too long', type: 'string_too_long' },
      { loc: ['body', 'name'], msg: 'blank', type: 'blank_name' },
    ]);
    expect(getFieldErrors(error)).toEqual([
      {
        path: 'content.source_materials',
        field: 'source_materials',
        message: 'השדה "חומרי מקור" ארוך מדי.',
      },
      { path: 'name', field: 'name', message: 'השדה "שם" אינו יכול להיות ריק.' },
    ]);
    expect(getExperimentErrorMessage(error)).toContain('חומרי מקור');
  });

  it('uses a generic field message for an unknown 422 type and falls back for other errors', () => {
    const unknown = httpError(422, [{ loc: ['body', 'scenario'], msg: 'x', type: 'something' }]);
    expect(getExperimentErrorMessage(unknown)).toBe('הערך בשדה "תרחיש" אינו תקין.');
    expect(getFieldErrors(new Error('x'))).toEqual([]);
    expect(getExperimentErrorMessage(new ApiError({ kind: 'network' }))).toMatch(/[\u0590-\u05FF]/);
  });
});
