import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { Occurrence, SubmissionOut } from '../api/monitoringApi.ts';
import { MessageText } from '../MessageText.tsx';
import {
  confirmedSubmissionLabel,
  noConfirmedSubmissionText,
  noOutputText,
  outputHeading,
  outputRegionLabel,
  partialOutputRegionLabel,
  repeatedSubmissionText,
  submissionIdLabel,
  submittedAtLabel,
} from '../messages.detail.he.ts';
import { formatPreciseTime } from '../model/formatTime.ts';
import { PlainText } from './PlainText.tsx';

/** One confirmed submission: its identifier, `submitted_at` and its text as stored. */
export function SubmissionView({ submission }: { submission: SubmissionOut }) {
  const submittedAt = formatPreciseTime(submission.submitted_at);
  return (
    <Stack spacing={1} data-output-kind="submission">
      <Typography variant="subtitle1" component="h5" sx={{ fontWeight: 600 }}>
        {confirmedSubmissionLabel}
      </Typography>
      <Typography variant="body2">
        {submissionIdLabel}: <bdi>{submission.submission_id}</bdi>
      </Typography>
      <Typography variant="body2">
        {submittedAtLabel}: <bdi title={`UTC ${submittedAt.utc}`}>{submittedAt.text}</bdi>
      </Typography>
      {submission.repeated ? (
        <Typography variant="body2">{repeatedSubmissionText}</Typography>
      ) : null}
      <PlainText text={submission.raw_output} label={outputRegionLabel} />
    </Stack>
  );
}

/**
 * Confirmed output and saved partial output are separate kinds and both show when both exist
 * (8.9). "No output recorded" and "unavailable" differ: an unavailable read is never worded as an
 * absence. Content that never reached the server is stated as not visible, not shown.
 */
export function OutputSection({ occurrence }: { occurrence: Occurrence }) {
  const submissionsState = occurrence.submissions_state;
  const partialState = occurrence.partial_output_state;
  const partial = partialState === 'present' ? occurrence.partial_output : null;
  const unavailable =
    submissionsState === 'unavailable' ||
    partialState === 'unavailable' ||
    (partialState === 'present' && !partial);
  const nothingRecorded = submissionsState === 'none_recorded' && partialState === 'none_recorded';
  return (
    <Stack spacing={2} component="section" aria-label={outputHeading} data-output-section>
      <Typography variant="h4" component="h4" sx={{ fontSize: '1.125rem' }}>
        {outputHeading}
      </Typography>
      {submissionsState === 'present'
        ? occurrence.submissions.map((submission) => (
            <SubmissionView key={submission.submission_id} submission={submission} />
          ))
        : null}
      {partial ? (
        <Stack spacing={1} data-output-kind="partial">
          <MessageText messageClass="MC-10" sx={{ fontWeight: 600 }} />
          <PlainText text={partial.text} label={partialOutputRegionLabel} />
        </Stack>
      ) : null}
      {unavailable ? <MessageText messageClass="MC-7" /> : null}
      {nothingRecorded ? <Typography data-output-absent>{noOutputText}</Typography> : null}
      {submissionsState === 'none_recorded' && partial ? (
        <Typography data-output-absent>{noConfirmedSubmissionText}</Typography>
      ) : null}
      <MessageText messageClass="MC-11" variant="body2" color="text.secondary" />
    </Stack>
  );
}
