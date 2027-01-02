import ReportProblemOutlinedIcon from '@mui/icons-material/ReportProblemOutlined';
import Alert from '@mui/material/Alert';
import Chip from '@mui/material/Chip';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import { useTheme } from '@mui/material/styles';
import Typography from '@mui/material/Typography';
import useMediaQuery from '@mui/material/useMediaQuery';
import { useRef, useState, type ReactNode } from 'react';
import type { ParticipantDetail as ParticipantDetailData } from '../api/monitoringApi.ts';
import { FreshnessBar } from '../list/FreshnessBar.tsx';
import { MessageText } from '../MessageText.tsx';
import {
  activitiesHeading,
  activitiesUnreadableText,
  definitionRefLabel,
  detailHeading,
  mismatchedHeading,
  noActivitiesText,
  participantUnreadableText,
  planFromAssignmentText,
  planFromRuntimeText,
  unplannedHeading,
} from '../messages.detail.he.ts';
import {
  coverageText,
  earlierStateText,
  missingEvidencePrefix,
  sourceLabels,
  technicalFailureChip,
} from '../messages.he.ts';
import { initialOccurrence } from '../model/detailModel.ts';
import type { EarlierState } from '../model/earlierStates.ts';
import { formatReadTime } from '../model/formatTime.ts';
import { toRowView } from '../model/rosterModel.ts';
import { ActivityDetail } from './ActivityDetail.tsx';
import { ActivityList } from './ActivityList.tsx';
import { ExperiencedConfigBlock } from './ConfigBlock.tsx';
import { SubmissionView } from './OutputSection.tsx';

function RecordedList({
  heading,
  records,
  children,
}: {
  heading: string;
  records: ParticipantDetailData['mismatched_submissions'];
  children: ReactNode;
}) {
  if (records.length === 0) {
    return null;
  }
  return (
    <Stack spacing={2} component="section" aria-label={heading}>
      <Typography variant="h3" component="h3" sx={{ fontSize: '1.375rem' }}>
        {heading}
      </Typography>
      {children}
      {records.map((record) => (
        <Stack key={record.submission.submission_id} spacing={1}>
          <ExperiencedConfigBlock experienced={record.experienced} />
          <SubmissionView submission={record.submission} />
        </Stack>
      ))}
    </Stack>
  );
}

/**
 * The detail of one participant: the header, the planned occurrences with the selected one, and
 * the records outside the plan. Nothing here writes: it only renders what was read.
 */
export function ParticipantDetail({
  detail,
  earlier,
  stale,
  refreshing,
  onRefresh,
}: {
  detail: ParticipantDetailData;
  earlier: ReadonlyMap<string, EarlierState>;
  stale: boolean;
  refreshing: boolean;
  onRefresh: () => void;
}) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const narrow = useMediaQuery(useTheme().breakpoints.down('md'));
  const occurrences = detail.occurrences ?? null;
  const selected =
    occurrences?.find((occurrence) => occurrence.activity_id === selectedId) ??
    (occurrences ? initialOccurrence(occurrences) : null);
  const row = detail.participant
    ? toRowView(detail.participant, {
        earlier: earlier.get(detail.participant.participant_id),
        stale,
      })
    : null;
  const planUnavailable = detail.plan.status === 'unavailable';
  const planNote =
    detail.plan.status === 'resolved'
      ? detail.plan.reference_source === 'runtime_records'
        ? planFromRuntimeText
        : planFromAssignmentText
      : null;

  return (
    <Stack spacing={3}>
      <Paper
        variant="outlined"
        component="section"
        aria-label={detailHeading}
        sx={{ p: { xs: 2, sm: 3 }, display: 'flex', flexDirection: 'column', gap: 1 }}
      >
        <Typography variant="h3" component="h3" sx={{ fontSize: '1.375rem' }}>
          {detailHeading}
          {row ? (
            <>
              {': '}
              <bdi data-participant-code>{row.code}</bdi>
            </>
          ) : null}
        </Typography>
        {row ? (
          <Stack spacing={0.5}>
            <Typography>
              {row.path} · <span data-state={row.state.value}>{row.state.label}</span> ·{' '}
              <bdi aria-label={row.count.label}>{row.count.text}</bdi>
            </Typography>
            {row.state.earlier ? (
              <Typography variant="body2" color="text.secondary" data-earlier-state>
                {earlierStateText(
                  row.state.earlier.label,
                  formatReadTime(row.state.earlier.readMarker),
                )}
              </Typography>
            ) : null}
            {row.state.messageClass ? (
              <MessageText messageClass={row.state.messageClass} variant="body2" />
            ) : null}
            {row.state.missingEvidence.length > 0 ? (
              <Typography variant="body2">
                {`${missingEvidencePrefix} ${row.state.missingEvidence.join(', ')}`}
              </Typography>
            ) : null}
            {row.indicators.includes('technical_failure') ? (
              <Chip
                icon={<ReportProblemOutlinedIcon />}
                label={technicalFailureChip}
                variant="outlined"
                size="small"
                sx={{ alignSelf: 'flex-start' }}
              />
            ) : null}
          </Stack>
        ) : (
          <Stack spacing={0.5}>
            <Typography>{participantUnreadableText}</Typography>
            <MessageText messageClass="MC-13" />
          </Stack>
        )}
        {planNote ? (
          <Typography variant="body2">
            {planNote}
            {detail.plan.definition_ref ? (
              <>
                {' · '}
                {definitionRefLabel}: <bdi>{detail.plan.definition_ref}</bdi>
              </>
            ) : null}
          </Typography>
        ) : null}
        {planUnavailable ? <MessageText messageClass="MC-9" variant="body2" /> : null}
        {!detail.coverage.complete ? (
          <Typography variant="body2">
            {coverageText(
              detail.coverage.affected_sources.map(
                (source) => sourceLabels[source as keyof typeof sourceLabels] ?? source,
              ),
            )}
          </Typography>
        ) : null}
        {detail.coverage.integrity_warning ? (
          <Alert severity="warning">
            <MessageText messageClass="MC-22" />
          </Alert>
        ) : null}
      </Paper>
      <FreshnessBar
        snapshot={detail.snapshot}
        sources={detail.sources}
        stale={stale}
        refreshing={refreshing}
        onRefresh={onRefresh}
      />
      <Stack spacing={2} component="section" aria-label={activitiesHeading}>
        <Typography variant="h3" component="h3" sx={{ fontSize: '1.375rem' }}>
          {activitiesHeading}
        </Typography>
        {occurrences === null ? (
          planUnavailable ? null : (
            <MessageText messageClass="MC-13" />
          )
        ) : occurrences.length === 0 ? (
          <Typography>{noActivitiesText}</Typography>
        ) : (
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={3} useFlexGap>
            <Paper
              variant="outlined"
              sx={{
                flexShrink: 0,
                width: { md: 280 },
                alignSelf: { xs: 'stretch', md: 'flex-start' },
                overflow: 'hidden',
                maxWidth: '100%',
              }}
            >
              <ActivityList
                occurrences={occurrences}
                selectedId={selected?.activity_id ?? null}
                onSelect={(activityId) => {
                  setSelectedId(activityId);
                  // The list stays above the detail on a narrow screen, so focus follows the choice.
                  if (narrow) {
                    headingRef.current?.focus();
                  }
                }}
              />
            </Paper>
            <Paper variant="outlined" sx={{ flexGrow: 1, minWidth: 0, p: { xs: 2, sm: 3 } }}>
              {selected ? <ActivityDetail occurrence={selected} headingRef={headingRef} /> : null}
            </Paper>
          </Stack>
        )}
        {occurrences === null && planUnavailable ? (
          <Typography>{activitiesUnreadableText}</Typography>
        ) : null}
      </Stack>
      <RecordedList heading={mismatchedHeading} records={detail.mismatched_submissions}>
        <MessageText messageClass="MC-23" />
      </RecordedList>
      <RecordedList heading={unplannedHeading} records={detail.submitted_without_plan}>
        {planUnavailable ? <MessageText messageClass="MC-9" /> : null}
      </RecordedList>
    </Stack>
  );
}
