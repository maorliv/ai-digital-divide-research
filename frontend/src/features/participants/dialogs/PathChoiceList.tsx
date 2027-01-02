import Box from '@mui/material/Box';
import FormControl from '@mui/material/FormControl';
import FormControlLabel from '@mui/material/FormControlLabel';
import FormHelperText from '@mui/material/FormHelperText';
import FormLabel from '@mui/material/FormLabel';
import Radio from '@mui/material/Radio';
import RadioGroup from '@mui/material/RadioGroup';
import Typography from '@mui/material/Typography';
import { choiceCountsText, choiceListLabel, currentPathLabel } from '../messages.he.ts';
import type { PathChoice } from './pathChoices.ts';

/**
 * Radio list in the preview's order. Nothing is preselected, highlighted or recommended. A path
 * that is not assignable is disabled and every reason is written as text under it.
 */
export function PathChoiceList({
  choices,
  selectedPathId,
  onSelect,
}: {
  choices: readonly PathChoice[];
  selectedPathId: string | null;
  onSelect: (pathId: string) => void;
}) {
  return (
    <FormControl component="fieldset" fullWidth>
      <FormLabel component="legend">{choiceListLabel}</FormLabel>
      <RadioGroup value={selectedPathId ?? ''} onChange={(event) => onSelect(event.target.value)}>
        {choices.map((choice) => {
          const describedBy = `path-choice-${choice.pathId}-details`;
          return (
            // Every option has the same frame: none is highlighted or recommended.
            <Box
              key={choice.pathId}
              sx={{
                border: 1,
                borderColor: 'divider',
                borderRadius: 1,
                px: 1.5,
                py: 1,
                mt: 1,
              }}
            >
              <FormControlLabel
                value={choice.pathId}
                disabled={!choice.assignable}
                control={<Radio slotProps={{ input: { 'aria-describedby': describedBy } }} />}
                label={choice.isCurrent ? `${choice.name} (${currentPathLabel})` : choice.name}
              />
              <FormHelperText id={describedBy} component="div" sx={{ marginInlineStart: 4 }}>
                <Typography variant="body2" component="p">
                  {choiceCountsText(choice.participantCount, choice.lockedCount)}
                </Typography>
                {choice.reasons.map((reason) => (
                  <Typography key={reason} variant="body2" component="p" color="text.primary">
                    {reason}
                  </Typography>
                ))}
              </FormHelperText>
            </Box>
          );
        })}
      </RadioGroup>
    </FormControl>
  );
}
