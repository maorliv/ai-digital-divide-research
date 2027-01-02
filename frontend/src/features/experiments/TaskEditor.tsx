import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import MenuItem from '@mui/material/MenuItem';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { useRef, useState, type FormEvent } from 'react';
import { createTask, updateTask, type TaskOut } from './api.ts';
import { FormField } from './FormField.tsx';
import { cardSx } from './surfaces.ts';
import { TASK_TYPE_OPTIONS, taskTypeLabel } from './taskTypes.ts';
import { useFocusOnFreeze } from './useFocusOnFreeze.ts';
import { useSave } from './useSave.ts';
import { useSavedBaseline } from './useUnsavedChangesGuard.ts';

interface TaskEditorProps {
  experimentId: string;
  /** Present when editing an existing task, absent when creating one. */
  task?: TaskOut;
  readOnly: boolean;
  onSaved: () => void;
}

const DEFAULT_TASK_TYPE = TASK_TYPE_OPTIONS[0].value;

export function TaskEditor({ experimentId, task, readOnly, onSaved }: TaskEditorProps) {
  const [name, setName] = useState(task?.name ?? '');
  const [description, setDescription] = useState(task?.description ?? '');
  // The type is chosen once, at creation. An existing task shows its type as fixed text.
  const [taskType, setTaskType] = useState<string>(DEFAULT_TASK_TYPE);
  const save = useSave();
  const form = useRef<HTMLFormElement>(null);
  const signature = JSON.stringify([name, description, taskType]);
  const baseline = useSavedBaseline(signature);
  useFocusOnFreeze(readOnly, form);

  // A read-only creation form is kept only to show text entered before the freeze.
  if (!task && readOnly && name === '' && description === '' && !save.message) {
    return null;
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const submitted = signature;
    void save.run(
      () =>
        task
          ? updateTask(task.id, { name, description })
          : createTask(experimentId, { name, description, task_type: taskType }),
      () => {
        if (task) {
          baseline.markSaved(submitted);
        } else {
          setName('');
          setDescription('');
          setTaskType(DEFAULT_TASK_TYPE);
        }
        onSaved();
      },
    );
  }

  const common = { readOnly, fieldErrors: save.fieldErrors };
  const editor = (
    <Stack component="form" ref={form} tabIndex={-1} spacing={2} onSubmit={handleSubmit}>
      {task ? (
        <Typography>{`סוג המשימה: ${taskTypeLabel(task.task_type)}`}</Typography>
      ) : (
        <TextField
          select
          label="סוג המשימה"
          value={taskType}
          onChange={(event) => {
            setTaskType(event.target.value);
          }}
          fullWidth
          slotProps={{ select: { readOnly }, inputLabel: { shrink: true } }}
        >
          {TASK_TYPE_OPTIONS.map((option) => (
            <MenuItem key={option.value} value={option.value}>
              {option.label}
            </MenuItem>
          ))}
        </TextField>
      )}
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
    return editor;
  }
  return (
    <Paper variant="outlined" sx={cardSx}>
      <Stack spacing={2}>
        <Typography variant="h2" component="h2">
          משימה חדשה
        </Typography>
        {editor}
      </Stack>
    </Paper>
  );
}
