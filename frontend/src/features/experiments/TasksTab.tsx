import Alert from '@mui/material/Alert';
import Divider from '@mui/material/Divider';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useRevalidator, useRouteLoaderData } from 'react-router';

import type { ExperimentDetail, TaskWithVariants } from './api.ts';
import { EXPERIMENT_ROUTE_ID } from './loaders.ts';
import { PlainText } from './PlainText.tsx';
import { cardSx, nestedSurfaceSx } from './surfaces.ts';
import { TaskEditor } from './TaskEditor.tsx';
import { variantForms } from './variantForms.ts';

function TaskCard({
  task,
  readOnly,
  onSaved,
}: {
  task: TaskWithVariants;
  readOnly: boolean;
  onSaved: () => void;
}) {
  const VariantForm = variantForms[task.task_type];
  return (
    <Paper variant="outlined" sx={cardSx} component="section" aria-label={`משימה: ${task.name}`}>
      <Stack spacing={3}>
        <Typography variant="h2" component="h2">
          {task.name}
        </Typography>
        <TaskEditor
          experimentId={task.experiment_id}
          task={task}
          readOnly={readOnly}
          onSaved={onSaved}
        />
        {VariantForm ? (
          <Stack spacing={3}>
            <Typography variant="h3" component="h3">
              גרסאות
            </Typography>
            {task.variants.length === 0 && <Typography>אין עדיין גרסאות למשימה זו.</Typography>}
            {task.variants.map((variant) => (
              <Paper key={variant.id} variant="outlined" sx={nestedSurfaceSx}>
                <Stack spacing={2}>
                  <VariantForm
                    taskId={task.id}
                    variant={variant}
                    readOnly={readOnly}
                    onSaved={onSaved}
                  />
                  <Divider />
                  <Typography variant="subtitle2" component="h4">
                    הוראות כפי ששמורות
                  </Typography>
                  <PlainText value={variant.instructions} />
                </Stack>
              </Paper>
            ))}
            {/* Always mounted so a freeze keeps the entered text; it hides itself when empty. */}
            <VariantForm taskId={task.id} readOnly={readOnly} onSaved={onSaved} />
          </Stack>
        ) : (
          <Alert severity="error">
            {`סוג המשימה "${task.task_type}" אינו מוכר, ולכן אי אפשר לערוך את הגרסאות שלו.`}
          </Alert>
        )}
      </Stack>
    </Paper>
  );
}

export function TasksTab() {
  const experiment = useRouteLoaderData(EXPERIMENT_ROUTE_ID) as ExperimentDetail;
  const revalidator = useRevalidator();
  const refresh = () => {
    void revalidator.revalidate();
  };

  return (
    <Stack spacing={3}>
      {experiment.tasks.length === 0 && <Typography>אין עדיין משימות בניסוי זה.</Typography>}
      {experiment.tasks.map((task) => (
        <TaskCard key={task.id} task={task} readOnly={experiment.frozen} onSaved={refresh} />
      ))}
      {/* Always mounted so a freeze keeps the entered text; it hides itself when empty. */}
      <TaskEditor experimentId={experiment.id} readOnly={experiment.frozen} onSaved={refresh} />
    </Stack>
  );
}
