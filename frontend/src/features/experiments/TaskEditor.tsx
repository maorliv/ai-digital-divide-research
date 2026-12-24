import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useState, type FormEvent } from 'react';

import { createTask, updateTask, type TaskOut } from './api.ts';
import { FormField } from './FormField.tsx';
import { useSave } from './useSave.ts';

interface TaskEditorProps {
  experimentId: string;
  /** Present when editing an existing task, absent when creating one. */
  task?: TaskOut;
  readOnly: boolean;
  onSaved: () => void;
}

export function TaskEditor({ experimentId, task, readOnly, onSaved }: TaskEditorProps) {
  const [name, setName] = useState(task?.name ?? '');
  const [description, setDescription] = useState(task?.description ?? '');
  const save = useSave();

  // A read-only creation form is kept only to show text entered before the freeze.
  if (!task && readOnly && name === '' && description === '' && !save.message) {
    return null;
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void save.run(
      () =>
        task
          ? updateTask(task.id, { name, description })
          : createTask(experimentId, { name, description, task_type: 'plain_text' }),
      () => {
        if (!task) {
          setName('');
          setDescription('');
        }
        onSaved();
      },
    );
  }

  const common = { readOnly, fieldErrors: save.fieldErrors };
  const form = (
    <Stack component="form" spacing={2} onSubmit={handleSubmit}>
      <FormField name="name" label="שם המשימה" value={name} onChange={setName} {...common} />
      <FormField
        name="description"
        label="תיאור"
        value={description}
        onChange={setDescription}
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
          {task ? 'שמירת המשימה' : 'יצירת משימה'}
        </Button>
      )}
    </Stack>
  );

  if (task) {
    return form;
  }
  return (
    <Paper variant="outlined" sx={{ p: 3 }}>
      <Stack spacing={2}>
        <Typography variant="h2" component="h2">
          משימה חדשה
        </Typography>
        {form}
      </Stack>
    </Paper>
  );
}
