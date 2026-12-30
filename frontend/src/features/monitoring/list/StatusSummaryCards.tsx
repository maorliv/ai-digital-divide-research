import ReportProblemOutlinedIcon from '@mui/icons-material/ReportProblemOutlined';
import Alert from '@mui/material/Alert';
import Chip from '@mui/material/Chip';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import type { MonitoringOverview } from '../api/monitoringApi.ts';
import { MessageText } from '../MessageText.tsx';
import {
  cardsHeading,
  coverageIncompleteText,
  coverageMarkLabel,
  sourceLabels,
  stateLabels,
  summaryUnavailableText,
  unavailableText,
} from '../messages.he.ts';
import { summaryAvailable, toCardViews } from '../model/summaryModel.ts';

/**
 * One card per state with its count. The cards are plain figures, not controls: the list has no
 * filter. An unavailable summary shows no number, and coverage and integrity follow the server.
 */
export function StatusSummaryCards({
  summary,
  coverage,
}: {
  summary: MonitoringOverview['summary'];
  coverage: MonitoringOverview['coverage'];
}) {
  const available = summaryAvailable(summary);
  const partial = !coverage.complete;
  return (
    <Stack spacing={2} component="section" aria-labelledby="monitoring-cards-heading">
      <Typography id="monitoring-cards-heading" variant="h3" component="h3">
        {cardsHeading}
      </Typography>
      {partial ? (
        <Alert severity="warning" data-testid="coverage-bar">
          <Typography>
            {`${coverageIncompleteText} ${coverage.affected_sources
              .map((source) => sourceLabels[source])
              .join(', ')}`}
          </Typography>
          {coverage.integrity_warning ? <MessageText messageClass="MC-22" /> : null}
        </Alert>
      ) : null}
      {available ? null : <Alert severity="error">{summaryUnavailableText}</Alert>}
      <Stack
        component="ul"
        direction="row"
        useFlexGap
        spacing={2}
        sx={{ flexWrap: 'wrap', listStyle: 'none', margin: 0, padding: 0 }}
      >
        {toCardViews(summary).map((card) => (
          <Paper
            key={card.state}
            component="li"
            variant="outlined"
            data-state-card={card.state}
            sx={{
              p: 2,
              minWidth: '9rem',
              flex: '1 1 9rem',
              display: 'flex',
              flexDirection: 'column',
              gap: 1,
            }}
          >
            <Typography sx={{ overflowWrap: 'anywhere' }}>{stateLabels[card.state]}</Typography>
            <Typography
              component="span"
              variant="h4"
              data-card-count={card.count === null ? 'unavailable' : card.count}
            >
              {card.count === null ? unavailableText : card.count}
            </Typography>
            {partial ? (
              <Chip
                icon={<ReportProblemOutlinedIcon />}
                label={coverageMarkLabel}
                variant="outlined"
                size="small"
                sx={{ alignSelf: 'flex-start' }}
              />
            ) : null}
          </Paper>
        ))}
      </Stack>
    </Stack>
  );
}
