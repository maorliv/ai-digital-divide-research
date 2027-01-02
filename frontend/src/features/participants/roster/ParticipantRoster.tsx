import CheckCircleOutlinedIcon from '@mui/icons-material/CheckCircleOutlined';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import Paper from '@mui/material/Paper';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Typography from '@mui/material/Typography';
import { useState, type ReactElement } from 'react';
import type { ParticipantState, ParticipantStatus } from '../api/participantsApi.ts';
import { CodeWithCopy } from './CodeWithCopy.tsx';
import { AssignmentDialog } from '../dialogs/AssignmentDialog.tsx';
import {
  assignButtonLabel,
  clearFiltersLabel,
  lockedRowText,
  lockNote,
  reassignButtonLabel,
  statusLabels,
} from '../messages.he.ts';

const statusIcons: Record<ParticipantStatus, ReactElement> = {
  unassigned: <RadioButtonUncheckedIcon />,
  assigned: <CheckCircleOutlinedIcon />,
  locked: <LockOutlinedIcon />,
};

const dateFormat = new Intl.DateTimeFormat('he-IL', { dateStyle: 'short', timeStyle: 'short' });

/** The status is an icon and text, so no state is conveyed by color alone. */
export function StatusChip({ status }: { status: ParticipantStatus }) {
  return <Chip icon={statusIcons[status]} label={statusLabels[status]} variant="outlined" />;
}

export function ParticipantRoster({
  experimentId,
  participants,
  allParticipants,
  pathNames,
  hasParticipants,
  onClearFilters,
}: {
  experimentId: string;
  /** The rows to show, after filtering. */
  participants: readonly ParticipantState[];
  /** The whole roster, which the assignment dialog uses for counts. */
  allParticipants: readonly ParticipantState[];
  pathNames: ReadonlyMap<string, string>;
  hasParticipants: boolean;
  /** Clears every filter. Offered when a filter leaves no row. */
  onClearFilters?: () => void;
}) {
  const [dialogParticipantId, setDialogParticipantId] = useState<string | null>(null);
  // The dialog is rendered in every branch: a filter that hides all rows must not close it.
  const dialog = dialogParticipantId ? (
    <AssignmentDialog
      experimentId={experimentId}
      participantId={dialogParticipantId}
      participants={allParticipants}
      onClose={() => setDialogParticipantId(null)}
    />
  ) : null;
  // One return with the dialog as its last child, so it keeps its position in the tree (and its
  // state) whether or not the filter leaves rows.
  return (
    <>
      {participants.length === 0 ? (
        <Paper variant="outlined" sx={{ p: { xs: 3, sm: 4 } }}>
          <Typography>
            {hasParticipants
              ? 'אין משתתפים שמתאימים לסינון. יש לנקות את הסינון כדי לראות את כולם.'
              : 'עדיין לא נוצרו משתתפים בניסוי הזה.'}
          </Typography>
          {hasParticipants && onClearFilters ? (
            <Button variant="outlined" onClick={onClearFilters} sx={{ mt: 2 }}>
              {clearFiltersLabel}
            </Button>
          ) : null}
        </Paper>
      ) : (
        <>
          <TableContainer component={Paper} variant="outlined">
            <Table aria-label="רשימת המשתתפים" sx={{ minWidth: 720 }}>
              <TableHead>
                <TableRow>
                  <TableCell>קוד</TableCell>
                  <TableCell>סטטוס</TableCell>
                  <TableCell>מסלול</TableCell>
                  <TableCell>נוצר ב</TableCell>
                  <TableCell>פעולות</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {participants.map((participant) => {
                  const locked = participant.status === 'locked';
                  return (
                    <TableRow key={participant.participant_id}>
                      <TableCell
                        component="th"
                        scope="row"
                        sx={{ fontFamily: 'monospace', whiteSpace: 'nowrap' }}
                      >
                        <CodeWithCopy code={participant.code} />
                      </TableCell>
                      <TableCell>
                        <StatusChip status={participant.status} />
                      </TableCell>
                      <TableCell>
                        {participant.assigned_path_id
                          ? (pathNames.get(participant.assigned_path_id) ?? 'מסלול לא ידוע')
                          : 'ללא מסלול'}
                      </TableCell>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>
                        <bdi>{dateFormat.format(new Date(participant.created_at))}</bdi>
                      </TableCell>
                      <TableCell>
                        <Button
                          variant="outlined"
                          size="small"
                          disabled={locked}
                          onClick={() => setDialogParticipantId(participant.participant_id)}
                        >
                          {participant.assigned_path_id ? reassignButtonLabel : assignButtonLabel}
                        </Button>
                        {locked ? (
                          <Typography variant="body2" sx={{ mt: 1 }}>
                            {lockedRowText}
                          </Typography>
                        ) : null}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TableContainer>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
            {lockNote}
          </Typography>
        </>
      )}
      {dialog}
    </>
  );
}
