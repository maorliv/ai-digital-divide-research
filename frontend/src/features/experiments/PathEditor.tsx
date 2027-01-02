import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward';
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import FormControl from '@mui/material/FormControl';
import IconButton from '@mui/material/IconButton';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Paper from '@mui/material/Paper';
import Select from '@mui/material/Select';
import Stack from '@mui/material/Stack';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Typography from '@mui/material/Typography';
import { visuallyHidden } from '@mui/utils';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { ConditionOut, PathOut, TaskWithVariants } from './api.ts';
import { savePath } from './api.ts';
import { describeIssue } from '../../shared/messages/reasonMessages.he.ts';
import { FormField } from './FormField.tsx';
import { nestedSurfaceSx } from './surfaces.ts';
import {
  addActivity,
  changeCondition,
  changeTask,
  changeVariant,
  draftFromActivities,
  draftSignature,
  issuesForActivity,
  moveActivity,
  removeActivity,
  toPathSave,
  toggleConditions,
  variantsForTask,
  type DraftActivity,
} from './pathEditorModel.ts';
import { PathValidationReport } from './PathValidationReport.tsx';
import { useFocusOnFreeze } from './useFocusOnFreeze.ts';
import { useSave } from './useSave.ts';
import { useUnsavedChangesGuard } from './useUnsavedChangesGuard.ts';

interface PathEditorProps {
  path: PathOut;
  tasks: TaskWithVariants[];
  conditions: ConditionOut[];
  readOnly: boolean;
  onSaved: () => void;
  /** This form replaced the one that was just saved, so keyboard focus must not be lost. */
  restoreFocus?: boolean;
}

/** The chosen condition is filled, so it stands out from the page by more than 3:1. */
const selectedConditionSx = {
  '& .MuiToggleButton-root.Mui-selected, & .MuiToggleButton-root.Mui-selected:hover': {
    bgcolor: 'primary.main',
    color: 'primary.contrastText',
  },
} as const;

type FocusButton = 'up' | 'down' | 'remove';

/** Focus target to apply once the changed rows are rendered. A null key means the add button. */
interface PendingFocus {
  key: string | null;
  button: FocusButton;
}

const ACTIVITY_REJECTED_MESSAGE =
  'אחת הפעילויות במסלול נדחתה. ייתכן שהמסלול עודכן בידי חוקר אחר. יש לרענן את הדף ולנסות שוב.';

/**
 * Editor of one linear path. The server decides whether the path is valid: this form only
 * collects the rows and sends them. The draft stays mounted through a failed save and a freeze.
 */
export function PathEditor({
  path,
  tasks,
  conditions,
  readOnly,
  onSaved,
  restoreFocus = false,
}: PathEditorProps) {
  const [name, setName] = useState(path.name);
  const [rows, setRows] = useState<DraftActivity[]>(() =>
    draftFromActivities(path.activities, tasks),
  );
  // The form is remounted with a new key after each successful save, so this is the last save.
  const [savedSignature] = useState(() => draftSignature(name, rows));
  const unsaved = draftSignature(name, rows) !== savedSignature;
  const [announcement, setAnnouncement] = useState('');
  const pendingFocus = useRef<PendingFocus | null>(null);
  const container = useRef<HTMLFormElement>(null);
  const addButton = useRef<HTMLButtonElement>(null);
  const saveButton = useRef<HTMLButtonElement>(null);
  // Set after a successful save until the reload remounts this form, so no edit is made in between.
  const [reloading, setReloading] = useState(false);
  const save = useSave();
  const busy = save.pending || reloading;
  // After a successful save the form is clean even though it stays mounted until the reload.
  useUnsavedChangesGuard(unsaved && !reloading);
  useFocusOnFreeze(readOnly, container);
  const { ai, noAi } = toggleConditions(conditions);
  // A 422 on an activity has no field of its own in this form, so it gets one Hebrew message.
  const activityRejected = save.fieldErrors.some((item) => item.path.startsWith('activities'));

  useEffect(() => {
    const target = pendingFocus.current;
    if (!target) {
      return;
    }
    pendingFocus.current = null;
    if (target.key === null) {
      addButton.current?.focus();
      return;
    }
    const find = (button: FocusButton) =>
      container.current?.querySelector<HTMLButtonElement>(
        `[data-row-key="${target.key}"][data-move="${button}"]`,
      );
    const wanted = find(target.button);
    // At the end of the list the pressed button is disabled, so focus its counterpart.
    if (wanted && !wanted.disabled) {
      wanted.focus();
    } else if (target.button !== 'remove') {
      find(target.button === 'up' ? 'down' : 'up')?.focus();
    }
  }, [rows]);

  useEffect(() => {
    // Only when focus was lost with the replaced form, never away from another control.
    if (restoreFocus && document.activeElement === document.body) {
      saveButton.current?.focus();
    }
  }, [restoreFocus]);

  function move(index: number, direction: -1 | 1) {
    const next = moveActivity(rows, index, direction);
    if (next === rows) {
      return;
    }
    pendingFocus.current = { key: rows[index].key, button: direction === -1 ? 'up' : 'down' };
    setRows(next);
    setAnnouncement(`פעילות הועברה למקום ${index + direction + 1} מתוך ${rows.length}.`);
  }

  function remove(index: number) {
    // Focus the row that takes the removed row's place, else the previous one, else the add button.
    const neighbor = rows[index + 1] ?? rows[index - 1];
    pendingFocus.current = { key: neighbor?.key ?? null, button: 'remove' };
    setRows(removeActivity(rows, index));
    setAnnouncement(`פעילות ${index + 1} הוסרה. נותרו ${rows.length - 1} פעילויות.`);
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (busy) {
      return;
    }
    void save.run(
      () => savePath(path.id, toPathSave(name, rows)),
      () => {
        setReloading(true);
        onSaved();
      },
    );
  }

  return (
    <Stack
      component="form"
      ref={container}
      tabIndex={-1}
      spacing={2}
      onSubmit={handleSubmit}
      sx={{ position: 'relative' }}
    >
      <FormField
        name="name"
        label="שם המסלול"
        value={name}
        onChange={setName}
        readOnly={readOnly || busy}
        fieldErrors={save.fieldErrors}
      />
      <PathValidationReport issues={path.issues} unsaved={unsaved} />
      <Stack component="ol" spacing={2} sx={{ listStyle: 'none', p: 0, m: 0 }}>
        {rows.map((row, index) => {
          const position = index + 1;
          const taskLabel = `משימה בפעילות ${position}`;
          const variantLabel = `גרסה בפעילות ${position}`;
          const rowIssues = issuesForActivity(path.issues, row.activityId);
          return (
            <Paper
              key={row.key}
              component="li"
              variant="outlined"
              sx={nestedSurfaceSx}
              aria-label={`פעילות ${position}`}
            >
              <Stack spacing={2}>
                <Typography variant="h3" component="h3">
                  {`פעילות ${position}`}
                </Typography>
                {/* Task and variant sit side by side on wide screens, in the same order. */}
                <Box
                  sx={{
                    display: 'grid',
                    gap: 2,
                    gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' },
                  }}
                >
                  <FormControl fullWidth>
                    <InputLabel id={`${row.key}-task`} shrink>
                      {taskLabel}
                    </InputLabel>
                    <Select
                      labelId={`${row.key}-task`}
                      label={taskLabel}
                      notched
                      value={row.taskId ?? ''}
                      readOnly={readOnly || busy}
                      onChange={(event) => {
                        setRows(changeTask(rows, index, event.target.value || null));
                      }}
                    >
                      {tasks.map((task) => (
                        <MenuItem key={task.id} value={task.id}>
                          {task.name}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                  <FormControl fullWidth disabled={row.taskId === null}>
                    <InputLabel id={`${row.key}-variant`} shrink>
                      {variantLabel}
                    </InputLabel>
                    <Select
                      labelId={`${row.key}-variant`}
                      label={variantLabel}
                      notched
                      value={row.variantId ?? ''}
                      readOnly={readOnly || busy}
                      onChange={(event) => {
                        setRows(changeVariant(rows, index, event.target.value || null));
                      }}
                    >
                      {variantsForTask(tasks, row.taskId).map((variant) => (
                        <MenuItem key={variant.id} value={variant.id}>
                          {variant.name}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </Box>
                {row.variantCleared && (
                  <Typography variant="body2" role="status">
                    המשימה שונתה ולכן הגרסה נוקתה. יש לבחור גרסה מחדש.
                  </Typography>
                )}
                <ToggleButtonGroup
                  exclusive
                  size="small"
                  color="primary"
                  sx={selectedConditionSx}
                  aria-label={`תנאי בפעילות ${position}`}
                  value={row.conditionId}
                  disabled={readOnly || busy}
                  onChange={(_, value: string | null) => {
                    setRows(changeCondition(rows, index, value));
                  }}
                >
                  {[noAi, ai].map((condition) =>
                    condition ? (
                      <ToggleButton key={condition.id} value={condition.id}>
                        {condition.display_name}
                      </ToggleButton>
                    ) : null,
                  )}
                </ToggleButtonGroup>
                {/* Display cues only: whether the path is valid is decided by the server. */}
                {row.variantId === null && !row.variantCleared && (
                  <Typography variant="body2" color="text.secondary">
                    טרם נבחרה גרסה.
                  </Typography>
                )}
                {row.conditionId === null && (
                  <Typography variant="body2" color="text.secondary">
                    טרם נבחר תנאי.
                  </Typography>
                )}
                {rowIssues.length > 0 && (
                  <ul aria-label={`בעיות בפעילות ${position}`}>
                    {rowIssues.map((issue, issueIndex) => (
                      <li key={`${issue.code}:${String(issueIndex)}`}>
                        <Typography variant="body2" color="error.dark">
                          {describeIssue({ code: issue.code })}
                        </Typography>
                      </li>
                    ))}
                  </ul>
                )}
                {!readOnly && (
                  <Stack direction="row" spacing={1}>
                    <IconButton
                      aria-label={`העברת פעילות ${position} למעלה`}
                      data-row-key={row.key}
                      data-move="up"
                      disabled={busy || index === 0}
                      onClick={() => {
                        move(index, -1);
                      }}
                    >
                      <ArrowUpwardIcon />
                    </IconButton>
                    <IconButton
                      aria-label={`העברת פעילות ${position} למטה`}
                      data-row-key={row.key}
                      data-move="down"
                      disabled={busy || index === rows.length - 1}
                      onClick={() => {
                        move(index, 1);
                      }}
                    >
                      <ArrowDownwardIcon />
                    </IconButton>
                    <IconButton
                      aria-label={`הסרת פעילות ${position}`}
                      color="error"
                      data-row-key={row.key}
                      data-move="remove"
                      disabled={busy}
                      onClick={() => {
                        remove(index);
                      }}
                    >
                      <DeleteOutlineIcon />
                    </IconButton>
                  </Stack>
                )}
              </Stack>
            </Paper>
          );
        })}
      </Stack>
      <Box role="status" aria-live="polite" sx={visuallyHidden}>
        {announcement}
      </Box>
      {save.message && <Alert severity="error">{save.message}</Alert>}
      {activityRejected && <Alert severity="error">{ACTIVITY_REJECTED_MESSAGE}</Alert>}
      {!readOnly && (
        <Stack direction="row" spacing={2}>
          <Button
            ref={addButton}
            variant="outlined"
            disabled={busy}
            onClick={() => {
              setRows(addActivity(rows));
            }}
          >
            הוספת פעילות
          </Button>
          <Button ref={saveButton} type="submit" variant="contained" disabled={busy}>
            שמירת המסלול
          </Button>
        </Stack>
      )}
    </Stack>
  );
}
