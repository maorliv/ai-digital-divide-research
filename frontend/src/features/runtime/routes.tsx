import type { RouteObject } from 'react-router';
import { ParticipantRuntimePage } from './ParticipantRuntimePage.tsx';

/** Participant routes of this feature. `app/` composes them under the participant area. */
export const runtimeRoutes: RouteObject[] = [{ index: true, element: <ParticipantRuntimePage /> }];
