import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useState, type FormEvent } from 'react';
import { useRevalidator, useRouteLoaderData } from 'react-router';
import { createPath, type ExperimentDetail } from './api.ts';
import { FormField } from './FormField.tsx';
import { EXPERIMENT_ROUTE_ID } from './loaders.ts';
import { PathEditor } from './PathEditor.tsx';
import { cardSx } from './surfaces.ts';
import { useSave } from './useSave.ts';
import { useUnsavedChangesGuard } from './useUnsavedChangesGuard.ts';

function NewPathForm({ experimentId, readOnly }: { experimentId: string; readOnly: boolean }) {
  const [name, setName] = useState('');
  const save = useSave();
  const revalidator = useRevalidator();
  useUnsavedChangesGuard(name !== '');
  // A read-only creation form is kept only to show text entered before the freeze.
  if (readOnly && name === '' && !save.message) {
    return null;
  }
  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void save.run(
      () => createPath(experimentId, name),
      () => {
        setName('');
        void revalidator.revalidate();
      },
    );
  }
  return (
    <Paper variant="outlined" sx={cardSx}>
      <Stack component="form" spacing={2} onSubmit={handleSubmit}>
        <Typography variant="h2" component="h2">
          מסלול חדש
        </Typography>
        <FormField
          name="name"
          label="שם המסלול החדש"
          value={name}
          onChange={setName}
          readOnly={readOnly}
          fieldErrors={save.fieldErrors}
        />
        {save.message && <Alert severity="error">{save.message}</Alert>}
        {!readOnly && (
          <Button
            type="submit"
            variant="contained"
            disabled={save.pending}
            sx={{ alignSelf: 'start' }}
          >
            יצירת מסלול
          </Button>
        )}
      </Stack>
    </Paper>
  );
}

export function PathsTab() {
  const experiment = useRouteLoaderData(EXPERIMENT_ROUTE_ID) as ExperimentDetail;
  const revalidator = useRevalidator();
  // The saved form is replaced after the reload. This tells the new one to take the focus back.
  const [savedPathId, setSavedPathId] = useState<string | null>(null);
  const refresh = (pathId: string) => {
    setSavedPathId(pathId);
    void revalidator.revalidate();
  };
  return (
    <Stack spacing={3}>
      {experiment.paths.length === 0 && <Typography>אין עדיין מסלולים בניסוי זה.</Typography>}
      {experiment.paths.map((path) => (
        <Paper
          key={path.id}
          variant="outlined"
          sx={cardSx}
          component="section"
          aria-label={`מסלול: ${path.name}`}
        >
          <Stack spacing={3}>
            <Typography variant="h2" component="h2">
              {path.name}
            </Typography>
            {/* A new version after a successful save remounts the form from the saved path. */}
            <PathEditor
              key={`${path.id}:${path.version}`}
              path={path}
              tasks={experiment.tasks}
              conditions={experiment.conditions}
              readOnly={experiment.frozen}
              onSaved={() => {
                refresh(path.id);
              }}
              restoreFocus={savedPathId === path.id}
            />
          </Stack>
        </Paper>
      ))}
      <NewPathForm experimentId={experiment.id} readOnly={experiment.frozen} />
    </Stack>
  );
}
