import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import { useState } from 'react';
import type { ParticipantState } from '../api/participantsApi.ts';
import {
  busyPreviewMessage,
  loadingPreviewMessage,
  noAssignablePathMessage,
  retryLabel,
} from '../messages.he.ts';
import { buildPathChoices } from './pathChoices.ts';
import { PathChoiceList } from './PathChoiceList.tsx';
import { useAssignmentPreview } from './useAssignmentPreview.ts';

/**
 * Fetches the preview and shows the choices. While the preview is loading, busy or failed there is
 * no list, no issue and no selection, so nothing can be confirmed from older data.
 */
export function PathChoicePicker({
  experimentId,
  participants,
  currentPathId,
  onSelectionChange,
}: {
  experimentId: string;
  participants: readonly ParticipantState[];
  currentPathId: string | null;
  /** Receives the selected path id, or null when nothing valid is selected. */
  onSelectionChange?: (pathId: string | null) => void;
}) {
  const { state, reload } = useAssignmentPreview(experimentId);
  const [selected, setSelected] = useState<string | null>(null);

  if (state.status === 'loading') {
    return <Alert severity="info">{loadingPreviewMessage}</Alert>;
  }
  if (state.status === 'busy' || state.status === 'failed') {
    return (
      <Alert
        severity={state.status === 'busy' ? 'warning' : 'error'}
        action={
          <Button color="inherit" onClick={reload}>
            {retryLabel}
          </Button>
        }
      >
        {state.status === 'busy' ? busyPreviewMessage : state.message}
      </Alert>
    );
  }

  const choices = buildPathChoices(state.preview, participants, currentPathId);
  // A selection that the current preview no longer allows is treated as no selection.
  const valid = choices.some((choice) => choice.pathId === selected && choice.assignable);
  const selectedPathId = valid ? selected : null;

  return (
    <>
      {choices.some((choice) => choice.assignable) ? null : (
        <Alert severity="warning">{noAssignablePathMessage}</Alert>
      )}
      <PathChoiceList
        choices={choices}
        selectedPathId={selectedPathId}
        onSelect={(pathId) => {
          setSelected(pathId);
          onSelectionChange?.(pathId);
        }}
      />
    </>
  );
}
