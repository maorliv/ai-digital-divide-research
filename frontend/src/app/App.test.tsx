// @vitest-environment jsdom
import { renderToString } from 'react-dom/server';
import { createMemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import { App } from './App.tsx';
import { appRoutes } from './routes.tsx';

function renderAt(path: string): string {
  return renderToString(<App router={createMemoryRouter(appRoutes, { initialEntries: [path] })} />);
}

describe('App role routing', () => {
  it('renders the participant entry page in the participant area', () => {
    expect(renderAt('/participant')).toContain('כניסה למחקר');
  });

  it('renders the researcher area', () => {
    expect(renderAt('/researcher')).toContain('אזור החוקר');
  });

  it('renders a Hebrew not-found page for an unknown path', () => {
    expect(renderAt('/unknown')).toContain('הדף לא נמצא');
  });
});
