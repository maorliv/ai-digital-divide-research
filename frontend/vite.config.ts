import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  server: {
    // The backend runs separately (README); the browser calls it through the same origin.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  test: {
    include: ['src/**/*.test.{ts,tsx}'],
    // Generous limits: the suite runs slower under load (parallel workers, CI), which made
    // async queries and whole tests time out without any behavior change.
    testTimeout: 30_000,
    setupFiles: ['src/test/setup.ts'],
  },
});
