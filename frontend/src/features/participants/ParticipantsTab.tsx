import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import { useRef, useState } from 'react';
import { useLoaderData } from 'react-router';
import type { ParticipantOverview, ParticipantStatus } from './api/participantsApi.ts';
import { CreationDialog } from './dialogs/CreationDialog.tsx';
import { useCreationSubmission } from './dialogs/useCreationSubmission.ts';
import {
  allPathsOption,
  createButtonLabel,
  noPathOption,
  pathFilterLabel,
  searchLabel,
  statusFilterLabel,
} from './messages.he.ts';
import { ParticipantRoster } from './roster/ParticipantRoster.tsx';
import { countParticipants, filterRoster } from './rosterModel.ts';
import { noPathFilter, useRosterFilters } from './useRosterFilters.ts';

export function ParticipantsTab() {
  const overview = useLoaderData<ParticipantOverview>();
  const { status, path, setStatus, setPath, clear } = useRosterFilters(
    overview.paths.map((candidate) => candidate.path_id),
  );
  // Search text lives in component state only: never in the URL, storage, a request or a log.
  const [search, setSearch] = useState('');
  const searchRef = useRef<HTMLInputElement>(null);
  const counts = countParticipants(overview.participants);
  const pathNames = new Map(overview.paths.map((path) => [path.path_id, path.path_name]));
  // Held here, above the dialog, so closing the dialog keeps a pending submission. A restored one
  // opens the dialog in the unknown state and sends nothing.
  const submission = useCreationSubmission(overview.experiment_id, pathNames);
  const [creating, setCreating] = useState(submission.phase === 'unknown');
  const visible = filterRoster(overview.participants, { status, path, search });

  return (
    <Stack spacing={3}>
      {!creating && submission.notice ? <Alert severity="info">{submission.notice}</Alert> : null}
      <Button
        variant="contained"
        onClick={() => setCreating(true)}
        sx={{ alignSelf: 'flex-start' }}
      >
        {createButtonLabel}
      </Button>
      <ToggleButtonGroup
        exclusive
        value={status ?? 'all'}
        onChange={(_event, value: ParticipantStatus | 'all' | null) =>
          setStatus(value === 'all' || value === null ? null : value)
        }
        aria-label={statusFilterLabel}
      >
        <ToggleButton value="all" aria-pressed={status === null}>
          {`הכול (${counts.all})`}
        </ToggleButton>
        <ToggleButton value="unassigned" aria-pressed={status === 'unassigned'}>
          {`ללא מסלול (${counts.unassigned})`}
        </ToggleButton>
        <ToggleButton value="assigned" aria-pressed={status === 'assigned'}>
          {`משויכים וניתנים לשינוי (${counts.assigned})`}
        </ToggleButton>
        <ToggleButton value="locked" aria-pressed={status === 'locked'}>
          {`נעולים (${counts.locked})`}
        </ToggleButton>
      </ToggleButtonGroup>
      <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap' }}>
        <TextField
          label={searchLabel}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          autoComplete="off"
          inputRef={searchRef}
          sx={{ minWidth: 240 }}
        />
        <TextField
          select
          label={pathFilterLabel}
          value={path ?? ''}
          onChange={(event) => setPath(event.target.value === '' ? null : event.target.value)}
          slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
          sx={{ minWidth: 240 }}
        >
          <option value="">{allPathsOption}</option>
          {overview.paths.map((candidate) => (
            <option key={candidate.path_id} value={candidate.path_id}>
              {candidate.path_name}
            </option>
          ))}
          <option value={noPathFilter}>{noPathOption}</option>
        </TextField>
      </Stack>
      <ParticipantRoster
        experimentId={overview.experiment_id}
        participants={visible}
        allParticipants={overview.participants}
        pathNames={pathNames}
        hasParticipants={counts.all > 0}
        onClearFilters={() => {
          clear();
          setSearch('');
          // The pressed button disappears with the empty state, so focus moves to the filters.
          searchRef.current?.focus();
        }}
      />
      {creating ? (
        <CreationDialog
          experimentId={overview.experiment_id}
          participants={overview.participants}
          pathNames={pathNames}
          submission={submission}
          onClose={() => setCreating(false)}
        />
      ) : null}
    </Stack>
  );
}
