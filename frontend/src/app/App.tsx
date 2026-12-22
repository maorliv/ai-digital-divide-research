import { RouterProvider, type createBrowserRouter } from 'react-router';

import { AppThemeProvider } from '../shared/theme/index.ts';

type AppRouter = ReturnType<typeof createBrowserRouter>;

export function App({ router }: { router: AppRouter }) {
  return (
    <AppThemeProvider>
      <RouterProvider router={router} />
    </AppThemeProvider>
  );
}
