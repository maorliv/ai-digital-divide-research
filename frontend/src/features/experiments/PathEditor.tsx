import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward';
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined';
import Alert from '@mui/material/Alert';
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
import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { ConditionOut, PathOut, TaskWithVariants } from './api.ts';
import { savePath } from './api.ts';
import { describeIssue } from '../../shared/messages/reasonMessages.he.ts';
import { FormField } from './FormField.tsx';
import {
  addActivity,
  changeCondition,
  changeTask,
  changeVariant,
  draftFromActivities,
  draftSignature,
  issuesAtPosition,
  moveActivity,
  removeActivity,
  toPathSave,
  toggleConditions,
  variantsForTask,
  type DraftActivity,
} from './pathEditorModel.ts';
import { PathValidationReport } from './PathValidationReport.tsx';
import { useSave } from './useSave.ts';

interface PathEditorProps {
  path: PathOut;
  tasks: TaskWithVariants[];
  conditions: ConditionOut[];
  readOnly: boolean;
  onSaved: () => void;
}

type MoveButton = 'up' | 'down';

/**
 * Editor of one linear path. The server decides whether the path is valid: this form only
 * collects the rows and sends them. The draft stays mounted through a failed save and a freeze.
 */
export function PathEditor({ path, tasks, conditions, readOnly, onSaved }: PathEditorProps) {
  const [name, setName] = useState(path.name);
  const [rows, setRows] = useState<DraftActivity[]>(() =>
    draftFromActivities(path.activities, tasks),
  );
  // The form is remounted with a new key after each successful save, so this is the last save.
  const [savedSignature] = useState(() => draftSignature(name, rows));
  const unsaved = draftSignature(name, rows) !== savedSignature;
  const [announcement, setAnnouncement] = useState('');
  // Row key and button to focus once the reordered rows are rendered.
  const pendingFocus = useRef<{ key: string; button: MoveButton } | null>(null);
  const container = useRef<HTMLFormElement>(null);
  const save = useSave();
  const { ai, noAi } = toggleConditions(conditions);

  useEffect(() => {
    const target = pendingFocus.current;
    if (!target) {
      return;
    }
    pendingFocus.current = null;
    const find = (button: MoveButton) =>
      container.current?.querySelector<HTMLButtonElement>(
        `[data-row-key="${target.key}"][data-move="${button}"]`,
      );
    const wanted = find(target.button);
    // At the end of the list the pressed button is disabled, so focus its counterpart.
    (wanted && !wanted.disabled ? wanted : find(target.button === 'up' ? 'down' : 'up'))?.focus();
  }, [rows]);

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
    setRows(removeActivity(rows, index));
    setAnnouncement(`פעילות ${index + 1} הוסרה. נותרו ${rows.length - 1} פעילויות.`);
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void save.run(() => savePath(path.id, toPathSave(name, rows)), onSaved);
  }

  return (
    <Stack component="form" ref={container} spacing={2} onSubmit={handleSubmit}>
      <FormField
        name="name"
        label="שם המסלול"
        value={name}
        onChange={setName}
        readOnly={readOnly}
        fieldErrors={save.fieldErrors}
      />
      <PathValidationReport issues={path.issues} unsaved={unsaved} />
      <Stack component="ol" spacing={2} sx={{ listStyle: 'none', p: 0, m: 0 }}>
        {rows.map((row, index) => {
          const position = index + 1;
          const taskLabel = `משימה בפעילות ${position}`;
          const variantLabel = `גרסה בפעילות ${position}`;
          const rowIssues = issuesAtPosition(path.issues, position);
          return (
            <Paper
              key={row.key}
              component="li"
              variant="outlined"
              sx={{ p: 2 }}
              aria-label={`פעילות ${position}`}
            >
              <Stack spacing={2}>
                <Typography variant="h3" component="h3">
                  {`פעילות ${position}`}
                </Typography>
                <FormControl fullWidth>
                  <InputLabel id={`${row.key}-task`}>{taskLabel}</InputLabel>
                  <Select
                    labelId={`${row.key}-task`}
                    label={taskLabel}
                    value={row.taskId ?? ''}
                    readOnly={readOnly}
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
                  <InputLabel id={`${row.key}-variant`}>{variantLabel}</InputLabel>
                  <Select
                    labelId={`${row.key}-variant`}
                    label={variantLabel}
                    value={row.variantId ?? ''}
                    readOnly={readOnly}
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
                {row.variantCleared && (
                  <Typography variant="body2" role="status">
                    המשימה שונתה ולכן הגרסה נוקתה. יש לבחור גרסה מחדש.
                  </Typography>
                )}
                <ToggleButtonGroup
                  exclusive
                  size="small"
                  aria-label={`תנאי בפעילות ${position}`}
                  value={row.conditionId}
                  disabled={readOnly}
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
                      disabled={index === 0}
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
                      disabled={index === rows.length - 1}
                      onClick={() => {
                        move(index, 1);
                      }}
                    >
                      <ArrowDownwardIcon />
                    </IconButton>
                    <IconButton
                      aria-label={`הסרת פעילות ${position}`}
                      color="error"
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
      <div role="status" aria-live="polite" style={{ position: 'absolute', left: -9999 }}>
        {announcement}
      </div>
      {save.message && <Alert severity="error">{save.message}</Alert>}
      {!readOnly && (
        <Stack direction="row" spacing={2}>
          <Button
            variant="outlined"
            onClick={() => {
              setRows(addActivity(rows));
            }}
          >
            הוספת פעילות
          </Button>
          <Button type="submit" variant="contained" disabled={save.pending}>
            שמירת המסלול
          </Button>
        </Stack>
      )}
    </Stack>
  );
}
