import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Typography from '@mui/material/Typography';
import type { UnmatchedRecord } from '../api/monitoringApi.ts';
import { MessageText } from '../MessageText.tsx';
import {
  notRecordedText,
  unavailableText,
  unmatchedColumnLabels,
  unmatchedHeading,
  unmatchedKindLabels,
  unmatchedTimeLabels,
} from '../messages.he.ts';
import { formatReadTime } from '../model/formatTime.ts';

const timeFields = ['started_at', 'ended_at', 'submitted_at'] as const;

function variantText(record: UnmatchedRecord): string {
  const variant = record.experienced.task_variant;
  if (!variant) {
    return notRecordedText;
  }
  return variant.name.status === 'available' && variant.name.text
    ? variant.name.text
    : unavailableText;
}

/**
 * Records of this experiment that match no participant or planned activity (12.4). Metadata only:
 * no output, no identifier and no count, and nothing is rendered when there are none.
 */
export function UnmatchedSection({ records }: { records: readonly UnmatchedRecord[] }) {
  if (records.length === 0) {
    return null;
  }
  return (
    <Stack spacing={1.5} component="section" aria-labelledby="monitoring-unmatched-heading">
      <Typography id="monitoring-unmatched-heading" variant="h3" component="h3">
        {unmatchedHeading}
      </Typography>
      <MessageText messageClass="MC-24" />
      <TableContainer component={Paper} variant="outlined">
        <Table aria-labelledby="monitoring-unmatched-heading" sx={{ minWidth: 640 }}>
          <TableHead>
            <TableRow>
              <TableCell>{unmatchedColumnLabels.kind}</TableCell>
              <TableCell>{unmatchedColumnLabels.variant}</TableCell>
              <TableCell>{unmatchedColumnLabels.times}</TableCell>
              <TableCell>{unmatchedColumnLabels.duration}</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {records.map((record, index) => {
              const times = timeFields.flatMap((field) => {
                const value = record[field];
                return value ? [{ field, value }] : [];
              });
              return (
                <TableRow key={record.submission_id ?? `${record.activity_id}-${index}`}>
                  <TableCell>{unmatchedKindLabels[record.kind]}</TableCell>
                  <TableCell>{variantText(record)}</TableCell>
                  <TableCell>
                    {times.length === 0
                      ? notRecordedText
                      : times.map(({ field, value }) => (
                          <Typography key={field} variant="body2">
                            {`${unmatchedTimeLabels[field]}: `}
                            <bdi>{formatReadTime(value)}</bdi>
                          </Typography>
                        ))}
                  </TableCell>
                  <TableCell>
                    <bdi>{record.duration_ms ?? notRecordedText}</bdi>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </TableContainer>
    </Stack>
  );
}
