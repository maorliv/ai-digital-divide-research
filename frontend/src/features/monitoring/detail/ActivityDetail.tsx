import ReportProblemOutlinedIcon from '@mui/icons-material/ReportProblemOutlined';
import Chip from '@mui/material/Chip';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { RefObject } from 'react';
import type { Occurrence } from '../api/monitoringApi.ts';
import { MessageText } from '../MessageText.tsx';
import { sourceLabels, technicalFailureChip } from '../messages.he.ts';
import {
  inputUnavailableSuffix,
  occurrenceStatusLabels,
  occurrenceStatusPrefix,
  permissionLabel,
  permissionNotEstablishedText,
  permissionValues,
} from '../messages.detail.he.ts';
import { occurrenceTitle } from '../model/detailModel.ts';
import { ExperiencedConfigBlock, PlannedConfigBlock } from './ConfigBlock.tsx';
import { OutputSection } from './OutputSection.tsx';
import { TimingBlock } from './TimingBlock.tsx';

function unavailableInputs(occurrence: Occurrence): string[] {
  return Object.entries(occurrence.inputs).flatMap(([name, input]) =>
    input.status === 'unavailable'
      ? [`${sourceLabels[name as keyof typeof sourceLabels] ?? name}: ${inputUnavailableSuffix}`]
      : [],
  );
}

/**
 * One occurrence, as props only: it uses no router and no hook. The permission is the assigned
 * access of the plan entry. In this release the chat is stated as unavailable on every occurrence,
 * and no record of AI use is read, so no absence of use is claimed.
 */
export function ActivityDetail({
  occurrence,
  headingRef,
}: {
  occurrence: Occurrence;
  headingRef?: RefObject<HTMLHeadingElement | null>;
}) {
  const permission = occurrence.permission;
  const inputs = unavailableInputs(occurrence);
  return (
    <Stack spacing={3} data-activity-id={occurrence.activity_id}>
      <Stack spacing={1}>
        <Typography
          variant="h3"
          component="h3"
          ref={headingRef}
          tabIndex={-1}
          sx={{ fontSize: '1.375rem' }}
        >
          {occurrenceTitle(occurrence)}
        </Typography>
        <Typography data-occurrence-status={occurrence.status}>
          {occurrenceStatusPrefix} {occurrenceStatusLabels[occurrence.status]}
        </Typography>
        {occurrence.technical_failure ? (
          <Stack spacing={0.5} sx={{ alignItems: 'flex-start' }}>
            <Chip
              icon={<ReportProblemOutlinedIcon />}
              label={technicalFailureChip}
              variant="outlined"
              size="small"
            />
            <MessageText messageClass="MC-12" />
          </Stack>
        ) : null}
        {inputs.length > 0 ? (
          <Stack spacing={0.5}>
            <MessageText messageClass="MC-13" />
            <Typography variant="body2">{inputs.join(', ')}</Typography>
          </Stack>
        ) : null}
        <Typography data-permission={permission.status}>
          {permissionLabel}: {permissionValues[permission.status]}
        </Typography>
        {permission.experienced_condition_established === false ? (
          <Typography variant="body2">{permissionNotEstablishedText}</Typography>
        ) : null}
        {!permission.chat_available ? (
          <MessageText messageClass="MC-5" variant="body2" color="text.secondary" />
        ) : null}
      </Stack>
      <PlannedConfigBlock planned={occurrence.planned} />
      <ExperiencedConfigBlock
        experienced={occurrence.experienced}
        unread={['progress', 'submissions'].some(
          (source) =>
            occurrence.inputs[source as keyof typeof sourceLabels]?.status === 'unavailable',
        )}
      />
      <TimingBlock timing={occurrence.timing} />
      <OutputSection occurrence={occurrence} />
    </Stack>
  );
}
