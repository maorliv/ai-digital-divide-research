import TextField from '@mui/material/TextField';

import type { FieldError } from './errorMessages.ts';

interface FormFieldProps {
  name: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  readOnly: boolean;
  fieldErrors: FieldError[];
  multiline?: boolean;
  /** Marks a required field the server reports as missing. Shown as text, not colour alone. */
  missing?: boolean;
  /** Helper text shown when there is no error and the field is not missing. */
  hint?: string;
}

/** Text field of an editor: `dir="auto"`, read-only for a frozen experiment, field message from the 422. */
export function FormField({
  name,
  label,
  value,
  onChange,
  readOnly,
  fieldErrors,
  multiline,
  missing,
  hint,
}: FormFieldProps) {
  const fieldError = fieldErrors.find((item) => item.field === name);
  return (
    <TextField
      label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      error={Boolean(fieldError)}
      helperText={fieldError?.message ?? (missing ? 'שדה חובה, עדיין חסר' : hint)}
      multiline={multiline}
      minRows={multiline ? 3 : undefined}
      fullWidth
      slotProps={{ input: { readOnly }, htmlInput: { dir: 'auto' }, inputLabel: { shrink: true } }}
    />
  );
}
