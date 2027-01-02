import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemButton from '@mui/material/ListItemButton';
import ListItemText from '@mui/material/ListItemText';
import type { Occurrence } from '../api/monitoringApi.ts';
import { activityListLabel, occurrenceStatusLabels } from '../messages.detail.he.ts';
import { occurrenceTitle } from '../model/detailModel.ts';

/** Every planned occurrence in plan order, future ones included. The selected one is marked in text and by `aria-current`. */
export function ActivityList({
  occurrences,
  selectedId,
  onSelect,
}: {
  occurrences: readonly Occurrence[];
  selectedId: string | null;
  onSelect: (activityId: string) => void;
}) {
  return (
    <List aria-label={activityListLabel} disablePadding>
      {occurrences.map((occurrence) => {
        const selected = occurrence.activity_id === selectedId;
        return (
          <ListItem key={occurrence.activity_id} disablePadding>
            <ListItemButton
              selected={selected}
              aria-current={selected ? 'true' : undefined}
              // The chosen activity has a bar at its start edge as well as the tint, so the choice
              // does not rest on a light background alone.
              sx={(theme) => ({
                borderInlineStart: `4px solid ${selected ? theme.palette.primary.main : 'transparent'}`,
              })}
              onClick={() => onSelect(occurrence.activity_id)}
            >
              <ListItemText
                primary={occurrenceTitle(occurrence)}
                secondary={occurrenceStatusLabels[occurrence.status]}
              />
            </ListItemButton>
          </ListItem>
        );
      })}
    </List>
  );
}
