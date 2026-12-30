import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useRef } from 'react';
import { rosterErrorMessage, useRosterOverview } from '../hooks/useRosterOverview.ts';
import { emptyRosterText, loadingText, retryLabel } from '../messages.he.ts';
import { toRowView } from '../model/rosterModel.ts';
import { FreshnessBar } from './FreshnessBar.tsx';
import { RosterTable } from './RosterTable.tsx';
import { StatusSummaryCards } from './StatusSummaryCards.tsx';
import { UnmatchedSection } from './UnmatchedSection.tsx';

/**
 * Loading, error, known empty roster and the roster are distinct states (15.7). The page reads
 * only at first and on the refresh control, and a failed refresh keeps the earlier data as stale.
 */
export function RosterPage({ experimentId }: { experimentId: string }) {
  const { load, refreshing, refresh } = useRosterOverview(experimentId);
  // The retry button disappears when the loading state replaces the error, so focus moves here.
  const regionRef = useRef<HTMLDivElement>(null);

  let content;
  if (load.kind === 'loading') {
    content = (
      <Typography role="status" sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
        <CircularProgress size={20} aria-hidden />
        {loadingText}
      </Typography>
    );
  } else if (load.kind === 'error') {
    content = (
      <Alert
        severity="error"
        action={
          <Button
            color="inherit"
            size="small"
            onClick={() => {
              regionRef.current?.focus();
              refresh();
            }}
          >
            {retryLabel}
          </Button>
        }
      >
        {rosterErrorMessage(load.error)}
      </Alert>
    );
  } else {
    const { overview, rows, earlier } = load.data;
    content = (
      <Stack spacing={3}>
        <FreshnessBar
          snapshot={overview.snapshot}
          sources={overview.sources}
          stale={load.stale}
          refreshing={refreshing}
          onRefresh={refresh}
        />
        <StatusSummaryCards summary={overview.summary} coverage={overview.coverage} />
        {rows.length === 0 ? (
          <Typography>{emptyRosterText}</Typography>
        ) : (
          <RosterTable
            rows={rows.map((row) =>
              toRowView(row, { earlier: earlier.get(row.participant_id), stale: load.stale }),
            )}
          />
        )}
        <UnmatchedSection records={overview.unmatched ?? []} />
      </Stack>
    );
  }
  return (
    <div ref={regionRef} tabIndex={-1}>
      {content}
    </div>
  );
}
