import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemButton from '@mui/material/ListItemButton';
import ListItemText from '@mui/material/ListItemText';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { useState, type FormEvent } from 'react';
import { Link, useLoaderData, useNavigate } from 'react-router';

import { createExperiment, type ExperimentSummary } from './api.ts';
import { EditabilityChip } from './EditabilityChip.tsx';
import { getExperimentErrorMessage, getFieldErrors } from './errorMessages.ts';
import { EXPERIMENTS_PATH } from './loaders.ts';

export function ExperimentListPage() {
  const experiments = useLoaderData<ExperimentSummary[]>();
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      const created = await createExperiment(name);
      await navigate(`${EXPERIMENTS_PATH}/${created.id}`);
    } catch (caught) {
      // The entered name stays in the field so the researcher can correct and retry.
      setError(caught);
    } finally {
      setPending(false);
    }
  }

  const nameError = getFieldErrors(error).find((item) => item.field === 'name');

  return (
    <Stack spacing={3}>
      <Typography variant="h1" component="h1">
        ניסויים
      </Typography>

      <Stack component="form" direction="row" spacing={2} onSubmit={handleSubmit}>
        <TextField
          label="שם הניסוי"
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={Boolean(nameError)}
          helperText={nameError?.message}
          slotProps={{ htmlInput: { dir: 'auto' } }}
          sx={{ flexGrow: 1 }}
        />
        <Button type="submit" variant="contained" disabled={pending}>
          יצירת ניסוי
        </Button>
      </Stack>
      {error !== null && !nameError && (
        <Alert severity="error">{getExperimentErrorMessage(error)}</Alert>
      )}

      {experiments.length === 0 ? (
        <Typography>אין עדיין ניסויים. ניתן ליצור את הניסוי הראשון באמצעות השדה למעלה.</Typography>
      ) : (
        <List aria-label="רשימת ניסויים">
          {experiments.map((experiment) => (
            <ListItem key={experiment.id} disablePadding>
              <ListItemButton component={Link} to={`${EXPERIMENTS_PATH}/${experiment.id}`}>
                <ListItemText primary={experiment.name} />
                <EditabilityChip frozen={experiment.frozen} />
              </ListItemButton>
            </ListItem>
          ))}
        </List>
      )}
    </Stack>
  );
}
