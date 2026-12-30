import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogTitle from '@mui/material/DialogTitle';
import Typography from '@mui/material/Typography';
import { useEffect, useRef, useState } from 'react';
import type { ParticipantState } from '../api/participantsApi.ts';
import { participantCodeMessages } from '../errorMessages.ts';
import { CodeWithCopy } from '../roster/CodeWithCopy.tsx';
import {
  assignCreatedLabel,
  assignmentAssignedText,
  assignmentNoneText,
  assignmentRefusedFallback,
  assignmentRefusedText,
  assignmentUnknownText,
  cancelLabel,
  clearPathLabel,
  closeLabel,
  createAnotherLabel,
  creationAlreadyExistedText,
  creationCodeLabel,
  creationConflictText,
  creationSendingText,
  creationCreatedNowText,
  creationDialogTitle,
  creationUnknownText,
  createSubmitLabel,
  freezeWarningCancelLabel,
  freezeWarningConfirmLabel,
  noPathChosenText,
  observedStateText,
  requestedPathText,
  retryCreationLabel,
} from '../messages.he.ts';
import { AssignmentDialog } from './AssignmentDialog.tsx';
import { FreezeWarning } from './FreezeWarning.tsx';
import { buildPathChoices } from './pathChoices.ts';
import { PathChoicePicker } from './PathChoicePicker.tsx';
import type { CreationSubmission } from './useCreationSubmission.ts';
import { useAssignmentPreview } from './useAssignmentPreview.ts';

type Step = 'choose' | 'warning';

/** Creation and assignment are separate outcomes and are written as separate statements. */
function AssignmentOutcome({
  result,
  pathNames,
}: {
  result: NonNullable<CreationSubmission['result']>;
  pathNames: ReadonlyMap<string, string>;
}) {
  const step = result.assignment;
  if (step?.outcome === 'none') return <Typography>{assignmentNoneText}</Typography>;
  if (step?.outcome === 'assigned') return <Typography>{assignmentAssignedText}</Typography>;
  const observed = result.observed_state;
  const observedPathId = observed?.assigned_path_id ?? null;
  const observedName = observedPathId === null ? null : (pathNames.get(observedPathId) ?? null);
  const showObserved = observed !== null && (observedPathId === null || observedName !== null);
  return (
    <>
      {step ? (
        <Alert severity={step.outcome === 'refused' ? 'warning' : 'info'}>
          {step.outcome === 'refused'
            ? assignmentRefusedText(
                (step.code ? participantCodeMessages[step.code] : undefined) ??
                  assignmentRefusedFallback,
              )
            : assignmentUnknownText}
        </Alert>
      ) : null}
      {showObserved ? <Typography>{observedStateText(observedName)}</Typography> : null}
    </>
  );
}

/**
 * A replay carries no assignment step, so the action depends on the observed state: offered only
 * for an unassigned participant when a path was requested. A first creation keeps the old rule.
 */
function canOfferAssignment(
  result: NonNullable<CreationSubmission['result']>,
  requestedPathId: string | null,
): boolean {
  if (!result.replayed) return result.assignment?.outcome !== 'assigned';
  return result.observed_state?.status === 'unassigned' && requestedPathId !== null;
}

/**
 * Creates one participant. The pending submission is held by the caller, so closing and reopening
 * this dialog never allocates a new identifier. While the outcome is unknown the only action is
 * the explicit same-request retry (or closing).
 */
export function CreationDialog({
  experimentId,
  participants,
  pathNames,
  submission,
  onClose,
}: {
  experimentId: string;
  /** The whole roster, for path counts and for the assignment action. */
  participants: readonly ParticipantState[];
  pathNames: ReadonlyMap<string, string>;
  submission: CreationSubmission;
  onClose: () => void;
}) {
  const { phase, frozen, result, message, notSaved, notice } = submission;
  const { state, reload } = useAssignmentPreview(experimentId);
  const [selected, setSelected] = useState<string | null>(null);
  const [step, setStep] = useState<Step>('choose');
  const [assigning, setAssigning] = useState(false);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const refocusTitle = useRef(false);

  // The buttons of the finished submission disappear on create-another, so focus would be lost.
  // The title is a stable, sensible place to continue from.
  useEffect(() => {
    if (refocusTitle.current && phase === 'compose') {
      refocusTitle.current = false;
      titleRef.current?.focus();
    }
  }, [phase]);

  const preview = state.status === 'ready' ? state.preview : null;
  const choices = preview ? buildPathChoices(preview, participants, null) : [];
  const selectedChoice = choices.find((choice) => choice.pathId === selected && choice.assignable);
  const composing = phase === 'compose' || phase === 'rejected';
  const sending = phase === 'sending';
  const showWarning = composing && step === 'warning' && !!preview && !preview.frozen;

  function submit(confirmation: string | undefined) {
    submission.send(selectedChoice?.pathId ?? null, selectedChoice?.name ?? null, confirmation);
    setStep('choose');
  }

  function proceed() {
    if (selectedChoice && preview && !preview.frozen) {
      setStep('warning');
    } else {
      submit(undefined);
    }
  }

  function createAnother() {
    submission.reset();
    setSelected(null);
    setStep('choose');
    refocusTitle.current = true;
    reload();
  }

  function finish() {
    submission.reset();
    onClose();
  }

  const created =
    result !== null && participants.some((p) => p.participant_id === result.participant_id);

  return (
    <>
      <Dialog
        open
        fullWidth
        maxWidth="sm"
        onClose={() => {
          if (!sending) (phase === 'unknown' ? onClose : finish)();
        }}
        aria-labelledby="creation-dialog-title"
      >
        <DialogTitle id="creation-dialog-title" ref={titleRef} tabIndex={-1}>
          {creationDialogTitle}
        </DialogTitle>
        <DialogContent>
          {notice ? (
            <Alert severity="info" sx={{ mb: 2 }}>
              {notice}
            </Alert>
          ) : null}
          {message && phase !== 'conflict' ? (
            <Alert severity={phase === 'unknown' ? 'warning' : 'error'} sx={{ mb: 2 }}>
              {message}
            </Alert>
          ) : null}
          {phase === 'conflict' ? (
            <Alert severity="error">{creationConflictText}</Alert>
          ) : phase === 'unknown' || sending ? (
            <>
              {sending || !notSaved ? (
                <Typography sx={{ mb: 1 }}>
                  {sending ? creationSendingText : creationUnknownText}
                </Typography>
              ) : null}
              <Typography>{requestedPathText(frozen?.pathName ?? null)}</Typography>
            </>
          ) : phase === 'confirmed' && result ? (
            <>
              <Typography sx={{ mb: 1 }}>
                {result.replayed ? creationAlreadyExistedText : creationCreatedNowText}
              </Typography>
              <Typography sx={{ mb: 1 }}>
                {`${creationCodeLabel}: `}
                <span dir="ltr" style={{ fontFamily: 'monospace', fontWeight: 'bold' }}>
                  <CodeWithCopy code={result.code} />
                </span>
              </Typography>
              <AssignmentOutcome result={result} pathNames={pathNames} />
            </>
          ) : showWarning && preview && selectedChoice ? (
            <FreezeWarning preview={preview} selectedPathName={selectedChoice.name} />
          ) : (
            <>
              <PathChoicePicker
                state={state}
                reload={reload}
                participants={participants}
                currentPathId={null}
                selectedPathId={selected}
                onSelect={setSelected}
              />
              {selectedChoice ? (
                <Button sx={{ mt: 1 }} onClick={() => setSelected(null)}>
                  {clearPathLabel}
                </Button>
              ) : (
                <Typography variant="body2" sx={{ mt: 1 }}>
                  {noPathChosenText}
                </Typography>
              )}
            </>
          )}
        </DialogContent>
        <DialogActions>
          {phase === 'conflict' ? (
            <Button variant="contained" onClick={finish}>
              {closeLabel}
            </Button>
          ) : phase === 'unknown' || sending ? (
            <>
              <Button variant="outlined" disabled={sending} onClick={onClose}>
                {closeLabel}
              </Button>
              <Button variant="contained" disabled={sending} onClick={submission.retry}>
                {retryCreationLabel}
              </Button>
            </>
          ) : phase === 'confirmed' ? (
            <>
              {result && canOfferAssignment(result, frozen?.pathId ?? null) ? (
                <Button
                  variant="outlined"
                  disabled={!created}
                  onClick={() => setAssigning(true)}
                  sx={{ marginInlineEnd: 'auto' }}
                >
                  {assignCreatedLabel}
                </Button>
              ) : null}
              <Button variant="outlined" onClick={createAnother}>
                {createAnotherLabel}
              </Button>
              <Button variant="contained" onClick={finish}>
                {closeLabel}
              </Button>
            </>
          ) : showWarning ? (
            <>
              <Button variant="outlined" onClick={onClose}>
                {freezeWarningCancelLabel}
              </Button>
              <Button variant="contained" onClick={() => submit(preview?.confirmation)}>
                {freezeWarningConfirmLabel}
              </Button>
            </>
          ) : (
            <>
              {phase === 'rejected' ? (
                <Button variant="outlined" onClick={createAnother} sx={{ marginInlineEnd: 'auto' }}>
                  {createAnotherLabel}
                </Button>
              ) : null}
              <Button variant="outlined" onClick={finish}>
                {cancelLabel}
              </Button>
              <Button variant="contained" onClick={proceed}>
                {createSubmitLabel}
              </Button>
            </>
          )}
        </DialogActions>
      </Dialog>
      {assigning && result ? (
        <AssignmentDialog
          experimentId={experimentId}
          participantId={result.participant_id}
          participants={participants}
          originalPathId={null}
          onClose={() => setAssigning(false)}
        />
      ) : null}
    </>
  );
}
