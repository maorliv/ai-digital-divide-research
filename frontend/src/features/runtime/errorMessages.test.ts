import { describe, expect, it } from 'vitest';
import { ApiError, getErrorMessage } from '../../shared/api/index.ts';
import {
  classifySubmissionFailure,
  runtimeCodeMessages,
  submissionFailureMessage,
  submissionSavedMessage,
} from './errorMessages.ts';

function refusal(status: number, code: string): ApiError {
  return new ApiError({ kind: 'http', status, detail: { code } });
}

describe('runtime submission message mapping', () => {
  it('maps a known non-confirmation and an unknown outcome to different messages', () => {
    const notConfirmed = submissionFailureMessage(refusal(503, 'submission_not_confirmed'));
    const unknown = submissionFailureMessage(refusal(503, 'submission_outcome_unknown'));
    expect(notConfirmed).toBe(runtimeCodeMessages.submission_not_confirmed);
    expect(unknown).toBe(runtimeCodeMessages.submission_outcome_unknown);
    expect(notConfirmed).not.toBe(unknown);
  });

  it('treats a missing response or an unexpected failure as an unknown outcome', () => {
    for (const error of [
      new ApiError({ kind: 'network' }),
      new ApiError({ kind: 'http', status: 500 }),
      refusal(503, 'some_future_code'),
      new Error('unexpected'),
    ]) {
      expect(classifySubmissionFailure(error)).toBe('unknown');
      expect(submissionFailureMessage(error)).toBe(runtimeCodeMessages.submission_outcome_unknown);
    }
  });

  it('keeps retry for both retry outcomes and supersedes on a moved server state', () => {
    expect(classifySubmissionFailure(refusal(503, 'submission_not_confirmed'))).toBe(
      'not_confirmed',
    );
    expect(classifySubmissionFailure(refusal(503, 'submission_outcome_unknown'))).toBe('unknown');
    for (const code of ['already_submitted', 'idempotency_key_reuse', 'activity_changed']) {
      expect(classifySubmissionFailure(refusal(409, code))).toBe('superseded');
    }
  });

  it('serves every runtime code from the central map', () => {
    for (const [code, message] of Object.entries(runtimeCodeMessages)) {
      expect(getErrorMessage(refusal(409, code))).toBe(message);
    }
  });

  it('claims a saved answer only in the confirmation message', () => {
    expect(submissionSavedMessage).toContain('נשמרה בהצלחה');
    for (const message of Object.values(runtimeCodeMessages)) {
      expect(message).not.toContain('נשמרה בהצלחה');
    }
  });
});
