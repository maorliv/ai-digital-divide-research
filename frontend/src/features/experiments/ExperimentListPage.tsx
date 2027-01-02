import ScienceOutlinedIcon from '@mui/icons-material/ScienceOutlined';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemButton from '@mui/material/ListItemButton';
import ListItemText from '@mui/material/ListItemText';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { Fragment, useState, type FormEvent } from 'react';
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

      <Paper variant="outlined" sx={{ p: { xs: 2, sm: 3 } }}>
        <Stack
          component="form"
          direction={{ xs: 'column', sm: 'row' }}
          spacing={2}
          onSubmit={handleSubmit}
          sx={{ alignItems: { xs: 'stretch', sm: 'flex-start' } }}
        >
          <TextField
            label="שם הניסוי"
            value={name}
            onChange={(event) => setName(event.target.value)}
            error={Boolean(nameError)}
            helperText={nameError?.message}
            slotProps={{ htmlInput: { dir: 'auto' } }}
            sx={{ flexGrow: 1 }}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={pending}
            sx={{ minHeight: 56, flexShrink: 0 }}
          >
            יצירת ניסוי
          </Button>
        </Stack>
        {error !== null && !nameError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {getExperimentErrorMessage(error)}
          </Alert>
        )}
      </Paper>

      {experiments.length === 0 ? (
        <Paper
          variant="outlined"
          sx={{ p: { xs: 3, sm: 4 }, display: 'flex', gap: 2, alignItems: 'center' }}
        >
          <Box aria-hidden sx={{ color: 'primary.main', display: 'flex' }}>
            <ScienceOutlinedIcon />
          </Box>
          <Typography>
            אין עדיין ניסויים. ניתן ליצור את הניסוי הראשון באמצעות השדה למעלה.
          </Typography>
        </Paper>
      ) : (
        <Paper variant="outlined" sx={{ overflow: 'hidden' }}>
          <List aria-label="רשימת ניסויים" disablePadding>
            {experiments.map((experiment, index) => (
              <Fragment key={experiment.id}>
                {index > 0 ? <Divider component="li" aria-hidden /> : null}
                <ListItem disablePadding>
                  <ListItemButton
                    component={Link}
                    to={`${EXPERIMENTS_PATH}/${experiment.id}`}
                    sx={{
                      px: { xs: 2, sm: 3 },
                      py: 2,
                      gap: 2,
                      flexWrap: 'wrap',
                    }}
                  >
                    <ListItemText
                      primary={experiment.name}
                      slotProps={{
                        primary: { sx: { fontWeight: 500, overflowWrap: 'anywhere' } },
                      }}
                      sx={{ my: 0, flex: '1 1 12rem' }}
                    />
                    <EditabilityChip frozen={experiment.frozen} />
                  </ListItemButton>
                </ListItem>
              </Fragment>
            ))}
          </List>
        </Paper>
      )}
    </Stack>
  );
}
