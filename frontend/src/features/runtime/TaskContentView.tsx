import Typography from '@mui/material/Typography';
import type { ActivityPayload } from './api/runtimeApi.ts';
import type { components } from '../../shared/api/index.ts';
import { ParticipantSurface } from './ParticipantSurface.tsx';
import { PlanCatalogView } from './PlanCatalogView.tsx';

type Content = ActivityPayload['content'];
type MobilePlanContent = components['schemas']['MobilePlanContent'];

/**
 * Selects the view from the typed content's `task_type` only, never from the condition,
 * task id or variant id (U-5). The caller shows the content-unavailable error when no view exists.
 */
export function TaskContentView({ content }: { content: Content }) {
  if (content.task_type === 'mobile_plan') {
    return <PlanCatalogView content={content as MobilePlanContent} />;
  }
  const source = (content as { source_materials?: unknown }).source_materials;
  if (typeof source === 'string' && source !== '') {
    return (
      <ParticipantSurface>
        <Typography
          component="div"
          dir="auto"
          sx={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', maxWidth: '72ch' }}
        >
          {source}
        </Typography>
      </ParticipantSurface>
    );
  }
  return null;
}
