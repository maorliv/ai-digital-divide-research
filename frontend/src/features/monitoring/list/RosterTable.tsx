import ErrorOutlineOutlinedIcon from '@mui/icons-material/ErrorOutlineOutlined';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
import ReportProblemOutlinedIcon from '@mui/icons-material/ReportProblemOutlined';
import Chip from '@mui/material/Chip';
import MuiLink from '@mui/material/Link';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Typography from '@mui/material/Typography';
import { Link } from 'react-router';
import { MessageText } from '../MessageText.tsx';
import {
  columnLabels,
  earlierStateText,
  missingEvidencePrefix,
  progressReadFailedText,
  readProblemChip,
  rosterTableLabel,
  staleRowChip,
  technicalFailureChip,
} from '../messages.he.ts';
import { formatReadTime } from '../model/formatTime.ts';
import type { RosterRowView } from '../model/rosterModel.ts';

/**
 * One row per participant with the four primary fields. Indicators sit beside them, and details,
 * versions, conditions, evidence and times are not list fields. The code links to the detail with
 * the opaque participant id, so no code is placed in a URL. The list has no search, sort or filter
 * control.
 */
export function RosterTable({ rows }: { rows: readonly RosterRowView[] }) {
  return (
    <TableContainer component={Paper} variant="outlined">
      <Table aria-label={rosterTableLabel} sx={{ minWidth: 760 }}>
        <TableHead>
          <TableRow>
            <TableCell>{columnLabels.code}</TableCell>
            <TableCell>{columnLabels.path}</TableCell>
            <TableCell>{columnLabels.state}</TableCell>
            <TableCell>{columnLabels.count}</TableCell>
            <TableCell>{columnLabels.markers}</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.key}>
              <TableCell component="th" scope="row" sx={{ whiteSpace: 'nowrap' }}>
                <MuiLink component={Link} to={`participants/${encodeURIComponent(row.key)}`}>
                  <bdi>{row.code}</bdi>
                </MuiLink>
              </TableCell>
              <TableCell>{row.path}</TableCell>
              <TableCell>
                <Stack spacing={0.5}>
                  <Typography
                    component="span"
                    data-state={row.state.value}
                    sx={{ fontWeight: 500 }}
                  >
                    {row.state.label}
                  </Typography>
                  {row.state.messageClass ? (
                    <MessageText
                      messageClass={row.state.messageClass}
                      variant="body2"
                      color="text.secondary"
                    />
                  ) : null}
                  {row.state.missingEvidence.length > 0 ? (
                    <Typography variant="body2" color="text.secondary">
                      {`${missingEvidencePrefix} ${row.state.missingEvidence.join(', ')}`}
                    </Typography>
                  ) : null}
                  {row.state.progressReadFailed ? (
                    <Typography variant="body2" color="text.secondary">
                      {progressReadFailedText}
                    </Typography>
                  ) : null}
                  {row.state.earlier ? (
                    <Typography variant="body2" color="text.secondary" data-earlier-state>
                      {earlierStateText(
                        row.state.earlier.label,
                        formatReadTime(row.state.earlier.readMarker),
                      )}
                    </Typography>
                  ) : null}
                </Stack>
              </TableCell>
              <TableCell sx={{ whiteSpace: 'nowrap' }}>
                <bdi aria-label={row.count.label}>{row.count.text}</bdi>
              </TableCell>
              <TableCell>
                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
                  {row.indicators.includes('read_problem') ? (
                    <Chip
                      icon={<ErrorOutlineOutlinedIcon />}
                      label={readProblemChip}
                      variant="outlined"
                      size="small"
                    />
                  ) : null}
                  {row.indicators.includes('technical_failure') ? (
                    <Chip
                      icon={<ReportProblemOutlinedIcon />}
                      label={technicalFailureChip}
                      variant="outlined"
                      size="small"
                    />
                  ) : null}
                  {row.indicators.includes('stale') ? (
                    <Chip
                      icon={<HistoryOutlinedIcon />}
                      label={staleRowChip}
                      variant="outlined"
                      size="small"
                    />
                  ) : null}
                </Stack>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
