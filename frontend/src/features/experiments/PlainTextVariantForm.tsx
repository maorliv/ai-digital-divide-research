import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import { useState, type FormEvent } from 'react';

import { createVariant, updateVariant, type VariantOut } from './api.ts';
import { FormField } from './FormField.tsx';
import { useSave } from './useSave.ts';

export interface VariantFormProps {
  taskId: string;
  /** Present when editing an existing variant, absent when creating one. */
  variant?: VariantOut;
  readOnly: boolean;
  onSaved: () => void;
}

/** Variant form of the `plain_text` task type. */
export function PlainTextVariantForm({ taskId, variant, readOnly, onSaved }: VariantFormProps) {
  const [name, setName] = useState(variant?.name ?? '');
  const [instructions, setInstructions] = useState(variant?.instructions ?? '');
  const [scenario, setScenario] = useState(variant?.scenario ?? '');
  const [sourceMaterials, setSourceMaterials] = useState(variant?.content.source_materials ?? '');
  const save = useSave();

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const body = {
      name,
      instructions,
      scenario,
      content: {
        task_type: 'plain_text' as const,
        schema_version: 1 as const,
        source_materials: sourceMaterials === '' ? null : sourceMaterials,
      },
    };
    void save.run(
      () => (variant ? updateVariant(variant.id, body) : createVariant(taskId, body)),
      () => {
        if (!variant) {
          setName('');
          setInstructions('');
          setScenario('');
          setSourceMaterials('');
        }
        onSaved();
      },
    );
  }

  const common = { readOnly, fieldErrors: save.fieldErrors };
  return (
    <Stack component="form" spacing={2} onSubmit={handleSubmit}>
      <FormField name="name" label="שם הגרסה" value={name} onChange={setName} {...common} />
      <FormField
        name="instructions"
        label="הוראות"
        value={instructions}
        onChange={setInstructions}
        multiline
        {...common}
      />
      <FormField
        name="scenario"
        label="תרחיש"
        value={scenario}
        onChange={setScenario}
        multiline
        {...common}
      />
      <FormField
        name="source_materials"
        label="חומרי מקור"
        value={sourceMaterials}
        onChange={setSourceMaterials}
        multiline
        {...common}
      />
      {save.message && <Alert severity="error">{save.message}</Alert>}
      {!readOnly && (
        <Button
          type="submit"
          variant="contained"
          disabled={save.pending}
          sx={{ alignSelf: 'start' }}
        >
          {variant ? 'שמירת הגרסה' : 'הוספת גרסה'}
        </Button>
      )}
    </Stack>
  );
}
