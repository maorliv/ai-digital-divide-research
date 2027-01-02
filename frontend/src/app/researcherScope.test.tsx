// @vitest-environment jsdom
import { renderToString } from 'react-dom/server';
import { createMemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';
import { App } from './App.tsx';
import { appRoutes } from './routes.tsx';

function renderAt(path: string): string {
  return renderToString(<App router={createMemoryRouter(appRoutes, { initialEntries: [path] })} />);
}

describe('researcher presentation scope', () => {
  it('adds the researcher header to the researcher area only', () => {
    expect(renderAt('/researcher')).toContain('<header');
    const participant = renderAt('/participant');
    expect(participant).not.toContain('<header');
    expect(participant).not.toContain('אזור החוקר');
  });
});
