import Box from '@mui/material/Box';
import Container from '@mui/material/Container';
import LinearProgress from '@mui/material/LinearProgress';
import Link from '@mui/material/Link';
import { ThemeProvider } from '@mui/material/styles';
import { useEffect, type ReactNode } from 'react';
import { Link as RouterLink, Outlet, useLocation, useMatches, useNavigation } from 'react-router';

import { researcherTheme, researcherSurfaceBorder } from '../shared/theme/researcherTheme.ts';
import { LoadingNotice } from './LoadingNotice.tsx';
import { EXPERIMENTS_LABEL, EXPERIMENTS_PATH, RESEARCHER_AREA_TITLE } from './researcherArea.ts';

function tabLabel(handle: unknown): string | null {
  if (typeof handle !== 'object' || handle === null || !('tab' in handle)) {
    return null;
  }
  const { tab } = handle as { tab?: { label?: unknown } };
  return typeof tab?.label === 'string' ? tab.label : null;
}

function experimentName(data: unknown): string | null {
  if (typeof data !== 'object' || data === null || !('name' in data)) {
    return null;
  }
  const { name } = data as { name?: unknown };
  return typeof name === 'string' ? name : null;
}

/**
 * The tab title is built from texts already on screen: the tab, the experiment name and the
 * area. The previous title comes back when the researcher area is left.
 */
function useResearcherTitle() {
  const matches = useMatches();
  const { pathname } = useLocation();
  const parts: string[] = [];
  for (const match of [...matches].reverse()) {
    const label = tabLabel(match.handle);
    if (label) parts.push(label);
    const name = experimentName(match.loaderData);
    if (name) parts.push(name);
  }
  if (parts.length === 0 && /\/researcher\/experiments\/?$/.test(pathname)) {
    parts.push(EXPERIMENTS_LABEL);
  }
  parts.push(RESEARCHER_AREA_TITLE);
  const title = [...new Set(parts)].join(' | ');

  useEffect(() => {
    const previous = document.title;
    return () => {
      document.title = previous;
    };
  }, []);
  useEffect(() => {
    document.title = title;
  }, [title]);
}

/**
 * The researcher area: the researcher presentation theme, a header with the way back to the
 * experiment list, and the main region. Role routing here is never a security boundary.
 */
export function ResearcherLayout({ children }: { children?: ReactNode }) {
  const navigation = useNavigation();
  const { pathname } = useLocation();
  useResearcherTitle();
  const onExperiments = pathname.startsWith(EXPERIMENTS_PATH);

  return (
    <ThemeProvider theme={researcherTheme}>
      <Box
        component="header"
        sx={{
          position: 'relative',
          bgcolor: 'background.paper',
          borderBottom: `1px solid ${researcherSurfaceBorder}`,
        }}
      >
        <Container
          maxWidth="lg"
          sx={{ display: 'flex', alignItems: 'center', gap: 3, minHeight: 56, flexWrap: 'wrap' }}
        >
          <Link
            component={RouterLink}
            to="/researcher"
            underline="none"
            color="primary"
            sx={{ fontWeight: 700, fontSize: '1.125rem' }}
          >
            {RESEARCHER_AREA_TITLE}
          </Link>
          <Box component="nav" aria-label={RESEARCHER_AREA_TITLE}>
            <Link
              component={RouterLink}
              to={EXPERIMENTS_PATH}
              underline={onExperiments ? 'always' : 'hover'}
              color="text.primary"
              aria-current={pathname === EXPERIMENTS_PATH ? 'page' : undefined}
              sx={{ display: 'inline-block', py: 1.5, fontWeight: onExperiments ? 700 : 500 }}
            >
              {EXPERIMENTS_LABEL}
            </Link>
          </Box>
        </Container>
        {/* Decorative: the page content itself states what is loading. */}
        {navigation.state === 'loading' ? (
          <LinearProgress
            aria-hidden
            sx={{ position: 'absolute', insetInline: 0, bottom: 0, height: 2 }}
          />
        ) : null}
      </Box>
      <Container component="main" maxWidth="lg" sx={{ py: { xs: 3, sm: 4 } }}>
        {children ?? <Outlet />}
      </Container>
    </ThemeProvider>
  );
}

/** Shown on the first load of a researcher route, while its loader runs. */
export function ResearcherLoading() {
  return (
    <ResearcherLayout>
      <LoadingNotice />
    </ResearcherLayout>
  );
}
