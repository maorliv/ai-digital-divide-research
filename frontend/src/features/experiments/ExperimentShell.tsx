import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import {
  Link,
  Outlet,
  useLoaderData,
  useLocation,
  useParams,
  type RouteObject,
} from 'react-router';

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
  const { experimentId } = useParams();
  // The tab stays marked on its nested pages too, such as a participant detail under monitoring.
  const segments = pathname.split('/');
  const shellIndex = experimentId ? segments.indexOf(experimentId) : -1;
  const tabSegment = shellIndex >= 0 ? segments[shellIndex + 1] : undefined;
  const active = tabs.find((tab) => tab.path === tabSegment)?.path ?? false;

  return (
    <Stack spacing={3}>
      <Stack spacing={1.5}>
        <Stack
          direction="row"
          spacing={2}
          useFlexGap
          sx={{ alignItems: 'center', flexWrap: 'wrap' }}
        >
          <Typography variant="h1" component="h1" sx={{ overflowWrap: 'anywhere', minWidth: 0 }}>
            {experiment.name}
          </Typography>
          <EditabilityChip frozen={experiment.frozen} />
        </Stack>
        <Typography color="text.secondary">
          {`${String(experiment.summary.assignable_path_count)} מתוך ${String(experiment.summary.path_count)} מסלולים ניתנים לשיוך`}
        </Typography>
      </Stack>
      {experiment.frozen && (
        // A standing fact of the page, not an event: it is not announced as an alert.
        <Alert severity="info" icon={<LockOutlinedIcon />} role="note">
          הניסוי ננעל לעריכה כי בוצע בו שיוך ראשון של משתתף, ולכן הוא במצב קריאה בלבד.
        </Alert>
      )}
      <Tabs
        value={active}
        aria-label="חלקי הניסוי"
        variant="scrollable"
        scrollButtons="auto"
        allowScrollButtonsMobile
      >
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
