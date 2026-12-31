import Typography from '@mui/material/Typography';

interface ChatPanelProps {
  activityId: string;
}

/**
 * Stands in for the `ChatPanel` that the `ai-interaction` feature exports (design PA-21). It has
 * the same props, draws the panel's single mock label and makes no request, because no chat
 * endpoint is assumed here. Spec 04, Batch 7 replaces it with the real component.
 */
export function ChatPanel({ activityId }: ChatPanelProps) {
  void activityId;
  return <Typography component="p">צ'אט מדומה – תשובות סינתטיות לצורכי הדגמה</Typography>;
}
