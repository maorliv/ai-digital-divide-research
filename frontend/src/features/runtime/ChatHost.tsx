import Box from '@mui/material/Box';
import { ChatPanel } from '../ai-interaction/index.ts';
import type { ActivityPayload, SessionState } from './api/runtimeApi.ts';

interface ChatHostProps {
  activity: ActivityPayload;
  activityState: SessionState['activity_state'];
}

/**
 * The region of the activity view that hosts the chat component (4.4, 10.5). Runtime only
 * decides whether it is mounted: it draws no label, passes nothing but the activity id and
 * never reads the component's request state, so the editor and submit stay usable.
 */
export function ChatHost({ activity, activityState }: ChatHostProps) {
  // Minimum V1 omits `ai_access_allowed`, so only a Full V1 payload can carry true.
  const available = activity.ai_access_allowed === true && activityState === 'in_progress';
  if (!available) {
    return null;
  }
  return (
    <Box data-chat-host="">
      {/* Keyed by activity, so a conversation of an earlier activity is never kept on screen. */}
      <ChatPanel key={activity.activity_id} activityId={activity.activity_id} />
    </Box>
  );
}
