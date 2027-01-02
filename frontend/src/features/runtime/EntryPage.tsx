import BadgeOutlinedIcon from '@mui/icons-material/BadgeOutlined';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { useState, type FormEvent } from 'react';
import { getErrorMessage } from '../../shared/api/index.ts';
import { enter, type SessionState } from './api/runtimeApi.ts';
import { storeCredential } from './credentialStore.ts';
import './errorMessages.ts';
import { StageCard } from './ParticipantSurface.tsx';
import { useDocumentTitle } from './useDocumentTitle.ts';

const entryHeading = 'כניסה למחקר';

interface EntryPageProps {
  onEntered: (session: SessionState) => void;
}

/** Entry with the participant code. The code is sent only in the request body. */
export function EntryPage({ onEntered }: EntryPageProps) {
  const [code, setCode] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  useDocumentTitle(entryHeading);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || code.trim() === '') {
      return;
    }
    setPending(true);
    setError(null);
    try {
      const response = await enter(code.trim());
      storeCredential(response.credential);
      onEntered(response.session);
    } catch (caught) {
      setError(caught);
    } finally {
      setPending(false);
    }
  }

  return (
    <StageCard icon={<BadgeOutlinedIcon />}>
      <Stack component="form" spacing={3} onSubmit={handleSubmit} noValidate>
        <Typography variant="h1" component="h1" tabIndex={-1} data-stage-focus="">
          {entryHeading}
        </Typography>
        <TextField
          label="קוד משתתף"
          value={code}
          onChange={(event) => setCode(event.target.value)}
          autoComplete="off"
          required
          fullWidth
          slotProps={{ htmlInput: { dir: 'auto' } }}
        />
        {error !== null && <Alert severity="error">{getErrorMessage(error)}</Alert>}
        <Button
          type="submit"
          variant="contained"
          size="large"
          fullWidth
          disabled={pending || code.trim() === ''}
          startIcon={pending ? <CircularProgress size={16} color="inherit" /> : undefined}
        >
          כניסה
        </Button>
      </Stack>
    </StageCard>
  );
}
