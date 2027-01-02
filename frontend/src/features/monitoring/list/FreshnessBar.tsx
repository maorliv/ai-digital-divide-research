import CheckCircleOutlineOutlinedIcon from '@mui/icons-material/CheckCircleOutlineOutlined';
import ErrorOutlineOutlinedIcon from '@mui/icons-material/ErrorOutlineOutlined';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
import RefreshOutlinedIcon from '@mui/icons-material/RefreshOutlined';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useRef } from 'react';
import type { MonitoringOverview } from '../api/monitoringApi.ts';
import { MessageText } from '../MessageText.tsx';
import {
  lastUpdateLabel,
  noAutoUpdateText,
  portionStatusLabels,
  readAtText,
  refreshDoneText,
  refreshingText,
  refreshLabel,
  retryLabel,
  sourceLabels,
  sourcesHeading,
  timeZoneNote,
} from '../messages.he.ts';
import { formatReadTime } from '../model/formatTime.ts';
import { portionOf } from '../model/portionModel.ts';

const portionIcons = {
  current: <CheckCircleOutlineOutlinedIcon fontSize="small" aria-hidden />,
  stale: <HistoryOutlinedIcon fontSize="small" aria-hidden />,
  unavailable: <ErrorOutlineOutlinedIcon fontSize="small" aria-hidden />,
} as const;

/**
 * The manual refresh, the server's last successful update and what each source is. Nothing here
 * refreshes by itself. The refresh button stays focusable while a refresh runs, so keyboard focus
 * is never lost, and a second press does nothing.
 */
export function FreshnessBar({
  snapshot,
  sources,
  stale,
  refreshing,
  onRefresh,
}: {
  snapshot: MonitoringOverview['snapshot'];
  sources: MonitoringOverview['sources'];
  stale: boolean;
  refreshing: boolean;
  onRefresh: () => void;
}) {
  const time = formatReadTime(snapshot.read_marker);
  const refreshRef = useRef<HTMLButtonElement>(null);
  return (
    <Paper
      variant="outlined"
      component="section"
      aria-label={sourcesHeading}
      sx={{ p: { xs: 2, sm: 3 }, display: 'flex', flexDirection: 'column', gap: 1.5 }}
    >
      <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center' }}>
        <Button
          ref={refreshRef}
          variant="outlined"
          startIcon={<RefreshOutlinedIcon />}
          aria-disabled={refreshing}
          onClick={() => {
            if (!refreshing) {
              onRefresh();
            }
          }}
        >
          {refreshing ? refreshingText : refreshLabel}
        </Button>
        <Typography sx={{ fontWeight: 500 }}>
          {lastUpdateLabel} <bdi>{time}</bdi> {timeZoneNote}
        </Typography>
      </Stack>
      <Typography variant="body2" color="text.secondary">
        {noAutoUpdateText}
      </Typography>
      <div role="status" aria-live="polite">
        {refreshing ? <Typography>{refreshingText}</Typography> : null}
        {stale ? (
          <Alert
            severity="warning"
            action={
              <RetryButton
                onRetry={() => {
                  // The notice disappears when the retry succeeds, so focus moves to the refresh button.
                  refreshRef.current?.focus();
                  onRefresh();
                }}
                busy={refreshing}
              />
            }
          >
            <MessageText messageClass="MC-6" time={time} />
          </Alert>
        ) : null}
        {!refreshing && !stale ? (
          <Typography variant="body2" color="text.secondary">
            {refreshDoneText}
          </Typography>
        ) : null}
      </div>
      <Stack component="ul" useFlexGap spacing={0.5} sx={{ listStyle: 'none', m: 0, p: 0 }}>
        {sources.map((source) => {
          const portion = portionOf(source, stale);
          if (portion === null) {
            return null;
          }
          const sourceTime = source.read_marker ? formatReadTime(source.read_marker) : null;
          return (
            <Typography
              key={source.source}
              component="li"
              variant="body2"
              data-source={source.source}
              data-portion={portion}
              sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}
            >
              {portionIcons[portion]}
              <span>{`${sourceLabels[source.source]}: ${portionStatusLabels[portion]}`}</span>
              {sourceTime ? <bdi>{readAtText(sourceTime)}</bdi> : null}
            </Typography>
          );
        })}
      </Stack>
    </Paper>
  );
}

function RetryButton({ onRetry, busy }: { onRetry: () => void; busy: boolean }) {
  return (
    <Button
      color="inherit"
      size="small"
      aria-disabled={busy}
      onClick={() => {
        if (!busy) {
          onRetry();
        }
      }}
    >
      {retryLabel}
    </Button>
  );
}
