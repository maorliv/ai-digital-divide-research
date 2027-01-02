import ArrowForwardOutlinedIcon from '@mui/icons-material/ArrowForwardOutlined';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useLayoutEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router';
import {
  detailErrorMessage,
  isParticipantNotFound,
  useParticipantDetail,
} from '../hooks/useParticipantDetail.ts';
import { retryLabel } from '../messages.he.ts';
import {
  detailBackLabel,
  detailLoadingText,
  participantNotFoundText,
} from '../messages.detail.he.ts';
import { ParticipantDetail } from './ParticipantDetail.tsx';
import { ParticipantHistory } from './ParticipantHistory.tsx';

function BackLink() {
  // One route segment up is the list. The list keeps its retained data and is not read again.
  return (
    <Button
      component={Link}
      to=".."
      variant="outlined"
      // Back points to the inline start, which is the right in a right-to-left page.
      startIcon={<ArrowForwardOutlinedIcon />}
      sx={{ alignSelf: 'flex-start' }}
    >
      {detailBackLabel}
    </Button>
  );
}

function DetailView({
  experimentId,
  participantId,
}: {
  experimentId: string;
  participantId: string;
}) {
  const { load, refreshing, refresh } = useParticipantDetail(experimentId, participantId);
  const [refreshCount, setRefreshCount] = useState(0);
  // The retry button disappears when the loading state replaces the error, so focus moves here.
  const regionRef = useRef<HTMLDivElement>(null);
  const notFound = load.kind === 'error' && isParticipantNotFound(load.error);
  // A refresh can end in the not-found page, and then the pressed button is gone. Focus moves in
  // the same commit, so it is never left on the page body.
  useLayoutEffect(() => {
    if (notFound && document.activeElement === document.body) {
      regionRef.current?.focus();
    }
  }, [notFound]);
  let content;
  if (load.kind === 'loading') {
    content = (
      <Typography role="status" sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
        <CircularProgress size={20} aria-hidden />
        {detailLoadingText}
      </Typography>
    );
  } else if (notFound) {
    content = (
      <Stack spacing={2} role="status" sx={{ alignItems: 'flex-start' }} data-not-found>
        <Typography variant="h3" component="h3" sx={{ fontSize: '1.375rem' }}>
          {participantNotFoundText}
        </Typography>
      </Stack>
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
        {detailErrorMessage(load.error)}
      </Alert>
    );
  } else {
    content = (
      <Stack spacing={3}>
        <ParticipantDetail
          detail={load.data.detail}
          earlier={load.data.earlier}
          stale={load.stale}
          refreshing={refreshing}
          onRefresh={() => {
            refresh();
            setRefreshCount((count) => count + 1);
          }}
        />
        {/* The history load starts only after the detail returned the full scope (FT-7). */}
        {load.data.detail.release_scope === 'full' ? (
          <ParticipantHistory
            experimentId={experimentId}
            participantId={participantId}
            occurrences={load.data.detail.occurrences ?? []}
            refreshCount={refreshCount}
          />
        ) : null}
      </Stack>
    );
  }
  return (
    <div ref={regionRef} tabIndex={-1}>
      {content}
    </div>
  );
}

/**
 * Route element of the detail. The identifier comes from the URL and is opaque. The page reads
 * only the detail of that participant: a deep link never loads the roster.
 */
export function ParticipantDetailPage() {
  const { experimentId, participantId } = useParams();
  return (
    <Stack spacing={3}>
      <BackLink />
      {experimentId && participantId ? (
        <DetailView
          key={`${experimentId}/${participantId}`}
          experimentId={experimentId}
          participantId={participantId}
        />
      ) : null}
    </Stack>
  );
}
