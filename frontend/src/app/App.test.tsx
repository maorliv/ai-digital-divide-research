import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { App } from './App.tsx';

describe('App', () => {
  it('renders the Hebrew application heading', () => {
    const html = renderToString(<App />);

    expect(html).toContain('<h1>מחקר פער דיגיטלי ובינה מלאכותית</h1>');
  });
});
