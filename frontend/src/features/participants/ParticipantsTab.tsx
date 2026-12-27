import Stack from '@mui/material/Stack';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import { useState } from 'react';
import { useLoaderData } from 'react-router';
import type { ParticipantOverview, ParticipantStatus } from './api/participantsApi.ts';
import { ParticipantRoster } from './roster/ParticipantRoster.tsx';
import { countParticipants, filterRoster } from './rosterModel.ts';

type StatusFilter = ParticipantStatus | null;

export function ParticipantsTab() {
  const overview = useLoaderData<ParticipantOverview>();
  const [status, setStatus] = useState<StatusFilter>(null);
  const counts = countParticipants(overview.participants);
  const pathNames = new Map(overview.paths.map((path) => [path.path_id, path.path_name]));
  const visible = filterRoster(overview.participants, { status });

  return (
    <Stack spacing={3}>
      <ToggleButtonGroup
        exclusive
        value={status ?? 'all'}
        onChange={(_event, value: StatusFilter | 'all' | null) =>
          setStatus(value === 'all' || value === null ? null : value)
        }
        aria-label="סינון לפי סטטוס"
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
      <ParticipantRoster
        experimentId={overview.experiment_id}
        participants={visible}
        allParticipants={overview.participants}
        pathNames={pathNames}
        hasParticipants={counts.all > 0}
      />
    </Stack>
  );
}
