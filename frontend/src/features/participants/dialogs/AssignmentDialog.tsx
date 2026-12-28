import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogTitle from '@mui/material/DialogTitle';
import Typography from '@mui/material/Typography';
import { useState } from 'react';
import { ApiError } from '../../../shared/api/index.ts';
import { assignPath, unassignPath, type ParticipantState } from '../api/participantsApi.ts';
import {
  assignButtonLabel,
  cancelLabel,
  continueLabel,
  dialogTitleAssign,
  dialogTitleReassign,
  freezeWarningCancelLabel,
  freezeWarningConfirmLabel,
  observedStateText,
  unassignButtonLabel,
  unassignConfirmLabel,
  unassignConfirmText,
} from '../messages.he.ts';
import { useParticipantAction } from '../useParticipantAction.ts';
import { FreezeWarning } from './FreezeWarning.tsx';
import { buildPathChoices } from './pathChoices.ts';
import { PathChoicePicker } from './PathChoicePicker.tsx';
import { useAssignmentPreview } from './useAssignmentPreview.ts';

type Step = 'choose' | 'warning' | 'unassign';

const pathRejectionCodes = new Set([
  'PATH_NOT_ASSIGNABLE',
  'PATH_NOT_FOUND',
  'PATH_NOT_IN_EXPERIMENT',
]);
const confirmationRejectionCodes = new Set(['CONFIRMATION_REQUIRED', 'CONFIRMATION_STALE']);

/**
 * Assignment, reassignment and removal for one participant. The warning, the path names, the
 * eligibility and the confirmation all come from the one preview held by this dialog, and every
 * request carries the path the dialog showed as current (`expected_path_id`, null when none).
 */
export function AssignmentDialog({
  experimentId,
  participantId,
  participants,
  originalPathId,
  onClose,
}: {
  experimentId: string;
  participantId: string;
  /** The whole roster. It only supplies counts and the observed state. */
  participants: readonly ParticipantState[];
  /**
   * The expected state of the write being recovered, when it differs from what the roster shows
   * now. Recovery after a creation passes null, so a newer assignment is never overwritten.
   */
  originalPathId?: string | null;
  onClose: () => void;
}) {
  const participant = participants.find((entry) => entry.participant_id === participantId);
  // Fixed when the dialog opens. A refreshed roster does not change it, so a retry after an
  // unknown outcome keeps the original expected state (criterion 6.12). Only ASSIGNMENT_CHANGED
  // replaces it, with the path the refreshed roster shows.
  const [expectedPathId, setExpectedPathId] = useState<string | null>(
    originalPathId === undefined ? (participant?.assigned_path_id ?? null) : originalPathId,
  );
  // The roster the failed request was sent against. Once the prop differs, the refresh arrived.
  const [staleRoster, setStaleRoster] = useState<readonly ParticipantState[] | null>(null);
  if (staleRoster !== null && participants !== staleRoster) {
    setStaleRoster(null);
    setExpectedPathId(participant?.assigned_path_id ?? null);
  }
  const { state, reload } = useAssignmentPreview(experimentId);
  const [selected, setSelected] = useState<string | null>(null);
  const [step, setStep] = useState<Step>('choose');
  const [outcomeUnknown, setOutcomeUnknown] = useState(false);
  const action = useParticipantAction();

  const preview = state.status === 'ready' ? state.preview : null;
  const choices = preview ? buildPathChoices(preview, participants, expectedPathId) : [];
  const selectedChoice = choices.find((choice) => choice.pathId === selected && choice.assignable);
  const showWarning = step === 'warning' && preview !== null && !preview.frozen && !!selectedChoice;

  async function perform(request: () => Promise<unknown>): Promise<void> {
    const rosterAtRequest = participants;
    setOutcomeUnknown(false);
    let failure: unknown = null;
    const ok = await action.run(async () => {
      try {
        return await request();
      } catch (error) {
        failure = error;
        throw error;
      }
    });
    if (ok) {
      onClose();
      return;
    }
    const code = failure instanceof ApiError ? failure.code : null;
    if (code !== null && pathRejectionCodes.has(code)) {
      setSelected(null);
      setStep('choose');
      reload();
    } else if (code !== null && confirmationRejectionCodes.has(code)) {
      // The refreshed warning needs a new confirmation. A frozen preview shows no warning.
      setStep('warning');
      reload();
    } else if (code === 'ASSIGNMENT_CHANGED') {
      // Another writer changed the participant. Show the observed path as current and expect it.
      setSelected(null);
      setStep('choose');
      setStaleRoster(rosterAtRequest);
      reload();
    } else if (code === 'ASSIGNMENT_NOT_CONFIRMED') {
      setOutcomeUnknown(true);
      setStep('choose');
      reload();
    }
  }

  function submitAssignment(confirmation: string | undefined) {
    if (!selectedChoice) return;
    void perform(() =>
      assignPath(participantId, {
        path_id: selectedChoice.pathId,
        expected_path_id: expectedPathId,
        confirmation,
      }),
    );
  }

  function proceed() {
    if (!preview || !selectedChoice) return;
    if (preview.frozen) {
      submitAssignment(undefined);
    } else {
      setStep('warning');
    }
  }

  const observedPathId = participant?.assigned_path_id ?? null;
  const observedName =
    observedPathId === null
      ? null
      : (choices.find((choice) => choice.pathId === observedPathId)?.name ?? null);

  return (
    <Dialog
      open
      fullWidth
      maxWidth="sm"
      onClose={() => {
        if (!action.pending) onClose();
      }}
      aria-labelledby="assignment-dialog-title"
    >
      <DialogTitle id="assignment-dialog-title">
        {expectedPathId === null ? dialogTitleAssign : dialogTitleReassign}
        {participant ? ` (${participant.code})` : ''}
      </DialogTitle>
      <DialogContent>
        {action.message ? (
          <Alert severity="error" sx={{ mb: 2 }}>
            {action.message}
          </Alert>
        ) : null}
        {outcomeUnknown && preview && (observedPathId === null || observedName !== null) ? (
          <Typography sx={{ mb: 2 }}>{observedStateText(observedName)}</Typography>
        ) : null}
        {step === 'unassign' ? (
          <Typography>{unassignConfirmText}</Typography>
        ) : showWarning && preview && selectedChoice ? (
          <FreezeWarning preview={preview} selectedPathName={selectedChoice.name} />
        ) : (
          <PathChoicePicker
            state={state}
            reload={reload}
            participants={participants}
            currentPathId={expectedPathId}
            selectedPathId={selected}
            onSelect={setSelected}
          />
        )}
      </DialogContent>
      <DialogActions>
        {step === 'unassign' ? (
          <>
            <Button variant="outlined" disabled={action.pending} onClick={() => setStep('choose')}>
              {cancelLabel}
            </Button>
            <Button
              variant="contained"
              color="error"
              disabled={action.pending}
              onClick={() => void perform(() => unassignPath(participantId, expectedPathId))}
            >
              {unassignConfirmLabel}
            </Button>
          </>
        ) : showWarning ? (
          <>
            <Button variant="outlined" disabled={action.pending} onClick={onClose}>
              {freezeWarningCancelLabel}
            </Button>
            <Button
              variant="contained"
              disabled={action.pending}
              onClick={() => submitAssignment(preview?.confirmation)}
            >
              {freezeWarningConfirmLabel}
            </Button>
          </>
        ) : (
          <>
            {expectedPathId !== null ? (
              <Button
                variant="outlined"
                color="error"
                disabled={action.pending}
                onClick={() => setStep('unassign')}
                sx={{ marginInlineEnd: 'auto' }}
              >
                {unassignButtonLabel}
              </Button>
            ) : null}
            <Button variant="outlined" disabled={action.pending} onClick={onClose}>
              {cancelLabel}
            </Button>
            <Button
              variant="contained"
              disabled={action.pending || !preview || !selectedChoice}
              onClick={proceed}
            >
              {preview?.frozen ? assignButtonLabel : continueLabel}
            </Button>
          </>
        )}
      </DialogActions>
    </Dialog>
  );
}
