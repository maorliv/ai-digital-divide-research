import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import { Link, Outlet, useLoaderData, useLocation, type RouteObject } from 'react-router';

import type { ExperimentDetail } from './api.ts';
import { EditabilityChip } from './EditabilityChip.tsx';
import { isTabHandle } from './tabRoutes.tsx';
import { UnsavedChangesProvider } from './UnsavedChangesProvider.tsx';

/** The header renders from loader data, so a revalidation by any child updates it. */
export function ExperimentShell({ tabRoutes }: { tabRoutes: RouteObject[] }) {
  const tabs = tabRoutes.flatMap((route) =>
    route.path && isTabHandle(route.handle)
      ? [{ path: route.path, label: route.handle.tab.label }]
      : [],
  );
  const experiment = useLoaderData<ExperimentDetail>();
  const { pathname } = useLocation();
  const active = tabs.find((tab) => pathname.endsWith(`/${tab.path}`))?.path ?? false;

  return (
    <Stack spacing={3}>
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        <Typography variant="h1" component="h1">
          {experiment.name}
        </Typography>
        <EditabilityChip frozen={experiment.frozen} />
      </Stack>
      <Typography>
        {`${String(experiment.summary.assignable_path_count)} מתוך ${String(experiment.summary.path_count)} מסלולים ניתנים לשיוך`}
      </Typography>
      {experiment.frozen && (
        <Typography>
          הניסוי ננעל לעריכה כי בוצע בו שיוך ראשון של משתתף, ולכן הוא במצב קריאה בלבד.
        </Typography>
      )}
      <Tabs value={active} aria-label="חלקי הניסוי">
        {tabs.map((tab) => (
          <Tab key={tab.path} component={Link} to={tab.path} value={tab.path} label={tab.label} />
        ))}
      </Tabs>
      <UnsavedChangesProvider>
        <Box>
          <Outlet />
        </Box>
      </UnsavedChangesProvider>
    </Stack>
  );
}
