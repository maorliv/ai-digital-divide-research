import Alert from '@mui/material/Alert';
import { useRouteError } from 'react-router';

import { getExperimentErrorMessage } from './errorMessages.ts';

/** Loader failures are shown with the same central Hebrew messages as save failures. */
export function RouteError() {
  const error = useRouteError();
  return <Alert severity="error">{getExperimentErrorMessage(error)}</Alert>;
}
