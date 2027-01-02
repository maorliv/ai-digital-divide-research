import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import { Component, type ReactNode } from 'react';
import { runtimeCodeMessages } from './errorMessages.ts';

interface Props {
  children: ReactNode;
}

interface State {
  failed: boolean;
}

/**
 * Contains a rendering failure of the task content view. It sends nothing and writes nothing,
 * so the persisted state and `started_at` stay as the server has them; the retry only renders
 * the same content again, which resumes the activity in progress.
 */
export class ContentErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) {
      return this.props.children;
    }
    return (
      <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
        <Alert severity="error">{runtimeCodeMessages.content_unavailable}</Alert>
        <Button variant="outlined" onClick={() => this.setState({ failed: false })}>
          ניסיון חוזר
        </Button>
      </Stack>
    );
  }
}
