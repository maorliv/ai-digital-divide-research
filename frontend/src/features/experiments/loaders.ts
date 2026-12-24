import type { LoaderFunctionArgs } from 'react-router';

import { listExperiments, readExperiment } from './api.ts';

export const EXPERIMENT_ROUTE_ID = 'experiment';
export const EXPERIMENTS_PATH = '/researcher/experiments';

export function experimentListLoader({ request }: LoaderFunctionArgs) {
  return listExperiments(request.signal);
}

/** The shell route owns the detail. Any feature can revalidate it to refresh the header. */
export function experimentShellLoader({ request, params }: LoaderFunctionArgs) {
  return readExperiment(String(params.experimentId), request.signal);
}
