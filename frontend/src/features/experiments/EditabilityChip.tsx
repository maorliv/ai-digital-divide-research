import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import Chip from '@mui/material/Chip';

/** Editability is shown with text and an icon, never by color alone. */
export function EditabilityChip({ frozen }: { frozen: boolean }) {
  return frozen ? (
    <Chip icon={<LockOutlinedIcon />} label="נעול לעריכה (קריאה בלבד)" variant="outlined" />
  ) : (
    <Chip icon={<EditOutlinedIcon />} label="ניתן לעריכה" variant="outlined" />
  );
}
