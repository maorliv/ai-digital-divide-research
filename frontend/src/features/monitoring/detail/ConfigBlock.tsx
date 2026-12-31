import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { ExperiencedConfig, PlannedConfig } from '../api/monitoringApi.ts';
import {
  configLabels,
  definitionRefLabel,
  experiencedHeading,
  experiencedNoneText,
  experiencedUnreadText,
  notRecordedConfigText,
  plannedHeading,
  plannedUnavailableText,
} from '../messages.detail.he.ts';
import { labelText } from '../model/detailModel.ts';

function Rows({ rows }: { rows: readonly [string, string][] }) {
  return (
    <Stack component="dl" spacing={0.5} sx={{ m: 0 }}>
      {rows.map(([label, value]) => (
        <Typography key={label} component="div" variant="body2">
          <dt style={{ display: 'inline' }}>{label}: </dt>
          <dd style={{ display: 'inline', margin: 0 }}>
            <bdi>{value}</bdi>
          </dd>
        </Typography>
      ))}
    </Stack>
  );
}

/**
 * The planned configuration of the occurrence. It is the plan's, shown on its own and never merged
 * with what the participant experienced.
 */
export function PlannedConfigBlock({ planned }: { planned: PlannedConfig | null | undefined }) {
  return (
    <Stack spacing={0.5} component="section" aria-label={plannedHeading} data-config="planned">
      <Typography variant="subtitle1" component="h5" sx={{ fontWeight: 600 }}>
        {plannedHeading}
      </Typography>
      {planned ? (
        <Rows
          rows={[
            [configLabels.task, labelText(planned.task.name) ?? notRecordedConfigText],
            [configLabels.variant, labelText(planned.task_variant.name) ?? notRecordedConfigText],
            [configLabels.condition, labelText(planned.condition.name) ?? notRecordedConfigText],
          ]}
        />
      ) : (
        <Typography variant="body2">{plannedUnavailableText}</Typography>
      )}
    </Stack>
  );
}

/** What Runtime recorded. A part that was not recorded is stated as such, never filled in from the plan. */
export function ExperiencedConfigBlock({
  experienced,
  unread = false,
}: {
  experienced: ExperiencedConfig | null | undefined;
  /** A source of this block failed to load, so a missing value is not an absence. */
  unread?: boolean;
}) {
  return (
    <Stack
      spacing={0.5}
      component="section"
      aria-label={experiencedHeading}
      data-config="experienced"
    >
      <Typography variant="subtitle1" component="h5" sx={{ fontWeight: 600 }}>
        {experiencedHeading}
      </Typography>
      {experienced ? (
        <Rows
          rows={[
            [
              configLabels.variant,
              labelText(experienced.task_variant?.name) ?? notRecordedConfigText,
            ],
            [
              configLabels.condition,
              labelText(experienced.condition?.name) ?? notRecordedConfigText,
            ],
            [definitionRefLabel, experienced.definition_ref ?? notRecordedConfigText],
          ]}
        />
      ) : (
        <Typography variant="body2">
          {unread ? experiencedUnreadText : experiencedNoneText}
        </Typography>
      )}
    </Stack>
  );
}
