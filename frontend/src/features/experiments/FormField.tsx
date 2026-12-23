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
}: FormFieldProps) {
  const fieldError = fieldErrors.find((item) => item.field === name);
  return (
    <TextField
      label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      error={Boolean(fieldError)}
      helperText={fieldError?.message}
      multiline={multiline}
      minRows={multiline ? 3 : undefined}
      fullWidth
      slotProps={{ input: { readOnly }, htmlInput: { dir: 'auto' } }}
    />
  );
}
