import type { ActivityPayload } from './api/runtimeApi.ts';

/** True when a view exists for the content's type and version. */
export function hasPresentation(content: ActivityPayload['content']): boolean {
  return (
    (content.task_type === 'plain_text' || content.task_type === 'mobile_plan') &&
    content.schema_version === 1
  );
}
