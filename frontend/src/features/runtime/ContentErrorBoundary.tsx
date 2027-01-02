import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import { Component, type ReactNode } from 'react';
import { runtimeCodeMessages } from './errorMessages.ts';
import { ParticipantSurface } from './ParticipantSurface.tsx';

interface Props {
  children: ReactNode;
  /** The content that the children render. Newly received content is rendered again. */
  content: unknown;
  /** Asks the server for the content again. */
  onRetry: () => void;
}

interface State {
  failed: boolean;
}

/**
 * Contains a rendering failure of the task content. The failure itself sends and writes
 * nothing. The retry repeats the start request, which resumes the activity in progress: the
 * server returns the same content and keeps its state and `started_at`.
 */
export class ContentErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidUpdate(previous: Props) {
    if (this.state.failed && previous.content !== this.props.content) {
      this.setState({ failed: false });
    }
  }

  render() {
    if (!this.state.failed) {
      return this.props.children;
    }
    return (
      <ParticipantSurface>
        <Stack spacing={2}>
          <Alert severity="error">{runtimeCodeMessages.content_unavailable}</Alert>
          <Button variant="outlined" onClick={this.props.onRetry} sx={{ alignSelf: 'flex-start' }}>
            ניסיון חוזר
          </Button>
        </Stack>
      </ParticipantSurface>
    );
  }
}
