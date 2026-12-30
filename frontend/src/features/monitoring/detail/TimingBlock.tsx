import ErrorOutlineOutlinedIcon from '@mui/icons-material/ErrorOutlineOutlined';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { Timing } from '../api/monitoringApi.ts';
import { MessageText } from '../MessageText.tsx';
import {
  durationsDifferText,
  invalidValueMarker,
  millisecondsUnit,
  timingFieldLabels,
  timingHeading,
  timingSourceLabel,
  timingStatusTexts,
  unavailableCauseText,
  utcLabel,
  zeroMeasuredText,
} from '../messages.detail.he.ts';
import { toTimedValueViews, type TimedValueView } from '../model/detailModel.ts';

function statusText(timing: Timing): string | null {
  switch (timing.marker) {
    case 'yet_to_start':
    case 'measurement_in_progress':
    case 'start_not_established':
    case 'read_failed':
      return timingStatusTexts[timing.marker];
    case 'unavailable':
      return timing.cause
        ? unavailableCauseText(timing.cause)
        : timingStatusTexts.unavailable_without_cause;
    default:
      return null;
  }
}

function valueText(view: TimedValueView): string {
  if (view.kind === 'time') {
    return view.text;
  }
  if (view.zero && !view.invalid) {
    return zeroMeasuredText;
  }
  return `${view.text} ${millisecondsUnit}${view.detail ? ` (${view.detail})` : ''}`;
}

/**
 * The stored start, end and duration with the Runtime operation each comes from. Nothing is
 * computed: there is no clock, no elapsed time and no rounding, and a measured zero is a zero.
 */
export function TimingBlock({ timing }: { timing: Timing }) {
  const status = statusText(timing);
  const views = toTimedValueViews(timing.values);
  const anyInvalid = views.some((view) => view.invalid);
  return (
    <Stack
      spacing={1}
      component="section"
      aria-label={timingHeading}
      data-timing-marker={timing.marker}
    >
      <Typography variant="h4" component="h4" sx={{ fontSize: '1.125rem' }}>
        {timingHeading}
      </Typography>
      {status ? <Typography>{status}</Typography> : null}
      {views.length > 0 ? (
        <Stack component="ul" useFlexGap spacing={0.5} sx={{ listStyle: 'none', m: 0, p: 0 }}>
          {views.map((view) => (
            <Typography
              key={view.key}
              component="li"
              data-field={view.field}
              data-source={view.source}
              data-invalid={view.invalid || undefined}
            >
              <span>{timingFieldLabels[view.field]}: </span>
              <bdi title={view.kind === 'time' ? `${utcLabel} ${view.detail ?? ''}` : undefined}>
                {valueText(view)}
              </bdi>
              {view.kind === 'time' && view.detail ? (
                <Typography component="span" variant="body2" color="text.secondary">
                  {' '}
                  (<bdi>{`${utcLabel}: ${view.detail}`}</bdi>)
                </Typography>
              ) : null}
              {view.invalid ? (
                <Typography
                  component="span"
                  color="error"
                  sx={{ display: 'inline-flex', gap: 0.5, alignItems: 'center', mx: 1 }}
                >
                  <ErrorOutlineOutlinedIcon fontSize="small" aria-hidden />
                  {invalidValueMarker}
                </Typography>
              ) : null}
              <Typography component="span" variant="body2" color="text.secondary">
                {' · '}
                {timingSourceLabel}: <bdi>{view.source}</bdi>
              </Typography>
            </Typography>
          ))}
        </Stack>
      ) : null}
      {timing.durations_differ ? <Typography>{durationsDifferText}</Typography> : null}
      {anyInvalid ? <MessageText messageClass="MC-18" /> : null}
    </Stack>
  );
}
