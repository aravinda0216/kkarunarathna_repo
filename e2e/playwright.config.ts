import { defineConfig } from '@playwright/test';

const baseURL = process.env['E2E_BASE_URL'] ?? 'http://localhost:4200';

export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  forbidOnly: !!process.env['CI'],
  retries: process.env['CI'] ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'applicant-360px',
      use: { browserName: 'chromium', viewport: { width: 360, height: 800 } },
    },
    {
      name: 'staff-1280px',
      use: { browserName: 'chromium', viewport: { width: 1280, height: 800 } },
    },
  ],
  // Reuses a running dev server (init.sh / evaluator); otherwise starts the SPA on :4200.
  webServer: {
    command: 'npx ng serve --port 4200',
    cwd: '../frontend',
    url: baseURL,
    reuseExistingServer: true,
    timeout: 180_000,
  },
});
