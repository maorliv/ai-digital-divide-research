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
import type { ReactElement } from 'react';
import type { ParticipantState, ParticipantStatus } from '../api/participantsApi.ts';
import { lockedRowText, lockNote, statusLabels } from '../messages.he.ts';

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
  participants,
  pathNames,
  hasParticipants,
}: {
  participants: readonly ParticipantState[];
  pathNames: ReadonlyMap<string, string>;
  hasParticipants: boolean;
}) {
  if (participants.length === 0) {
    return (
      <Typography>
        {hasParticipants
          ? 'אין משתתפים שמתאימים לסינון. יש לנקות את הסינון כדי לראות את כולם.'
          : 'עדיין לא נוצרו משתתפים בניסוי הזה.'}
      </Typography>
    );
  }
  return (
    <>
      <TableContainer component={Paper} variant="outlined">
        <Table aria-label="רשימת המשתתפים">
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
                  <TableCell component="th" scope="row" sx={{ fontFamily: 'monospace' }}>
                    {participant.code}
                  </TableCell>
                  <TableCell>
                    <StatusChip status={participant.status} />
                  </TableCell>
                  <TableCell>
                    {participant.assigned_path_id
                      ? (pathNames.get(participant.assigned_path_id) ?? 'מסלול לא ידוע')
                      : 'ללא מסלול'}
                  </TableCell>
                  <TableCell>{dateFormat.format(new Date(participant.created_at))}</TableCell>
                  <TableCell>
                    {/* The assignment dialogs belong to S02-B06 and S02-B07. */}
                    <Button variant="outlined" size="small" disabled>
                      שינוי שיוך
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
      <Typography variant="body2" sx={{ mt: 2 }}>
        {lockNote}
      </Typography>
    </>
  );
}
