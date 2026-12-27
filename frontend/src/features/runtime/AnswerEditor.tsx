import TextField from '@mui/material/TextField';

interface AnswerEditorProps {
  value: string;
  onChange: (value: string) => void;
}

/**
 * The one plain-text answer entry for every task variant (10.26). It is identical in every
 * condition and is never disabled or hidden by any chat state.
 */
export function AnswerEditor({ value, onChange }: AnswerEditorProps) {
  return (
    <TextField
      label="התשובה שלך"
      value={value}
      onChange={(event) => onChange(event.target.value)}
      multiline
      minRows={8}
      fullWidth
      autoComplete="off"
      slotProps={{ htmlInput: { dir: 'auto' } }}
    />
  );
}
