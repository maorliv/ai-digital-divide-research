import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import type { ParticipantState } from '../api/participantsApi.ts';
import {
  busyPreviewMessage,
  loadingPreviewMessage,
  noAssignablePathMessage,
  retryLabel,
} from '../messages.he.ts';
import { buildPathChoices } from './pathChoices.ts';
import { PathChoiceList } from './PathChoiceList.tsx';
import type { PreviewState } from './useAssignmentPreview.ts';

/**
 * Shows the choices of one preview state. While the preview is loading, busy or failed there is
 * no list, no issue and no selection, so nothing can be confirmed from older data.
 */
export function PathChoicePicker({
  state,
  reload,
  participants,
  currentPathId,
  selectedPathId,
  onSelect,
}: {
  state: PreviewState;
  reload: () => void;
  participants: readonly ParticipantState[];
  currentPathId: string | null;
  selectedPathId: string | null;
  onSelect: (pathId: string) => void;
}) {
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
  const valid = choices.some((choice) => choice.pathId === selectedPathId && choice.assignable);
  return (
    <>
      {choices.some((choice) => choice.assignable) ? null : (
        <Alert severity="warning">{noAssignablePathMessage}</Alert>
      )}
      <PathChoiceList
        choices={choices}
        selectedPathId={valid ? selectedPathId : null}
        onSelect={onSelect}
      />
    </>
  );
}
