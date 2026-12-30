import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Typography from '@mui/material/Typography';
import { useRosterOverview } from '../hooks/useRosterOverview.ts';
import { emptyRosterText, loadingText, retryLabel } from '../messages.he.ts';
import { toRowView } from '../model/rosterModel.ts';
import { RosterTable } from './RosterTable.tsx';

/** Loading, error, known empty roster and the roster are four distinct states (15.7). */
export function RosterPage({ experimentId }: { experimentId: string }) {
  const load = useRosterOverview(experimentId);
  if (load.kind === 'loading') {
    return (
      <Typography role="status" sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
        <CircularProgress size={20} aria-hidden />
        {loadingText}
      </Typography>
    );
  }
  if (load.kind === 'error') {
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" onClick={load.retry}>
            {retryLabel}
          </Button>
        }
      >
        {load.message}
      </Alert>
    );
  }
  if (load.rows.length === 0) {
    return <Typography>{emptyRosterText}</Typography>;
  }
  return <RosterTable rows={load.rows.map(toRowView)} />;
}
