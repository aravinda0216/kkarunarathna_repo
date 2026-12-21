import { defineConfig } from '@playwright/test';

const JOURNEYS = /E11-S4\.spec\.ts$/;
const VISUAL = /visual\/.*\.spec\.ts$/;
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
      testIgnore: [JOURNEYS, VISUAL],
      use: { browserName: 'chromium', viewport: { width: 360, height: 800 } },
    },
    {
      name: 'staff-1280px',
      testIgnore: [JOURNEYS, VISUAL],
      use: { browserName: 'chromium', viewport: { width: 1280, height: 800 } },
    },
    {
      // Cross-role journeys (E11-S4) open one context per role at that role's target viewport.
      // They change global state (policy, business date): run them alone with --project=journeys on a
      // freshly restarted backend, after the screen specs (npm run test:journeys).
      // Visual baselines (tests/visual): Linux PNGs from the CI e2e-visual job. Run alone on a
      // freshly started backend (npm run test:visual) so the seeded data is unchanged.
      name: 'visual-360px',
      testMatch: VISUAL,
      use: { browserName: 'chromium', viewport: { width: 360, height: 800 } },
    },
    {
      name: 'visual-1280px',
      testMatch: VISUAL,
      use: { browserName: 'chromium', viewport: { width: 1280, height: 800 } },
    },
    {
      name: 'journeys',
      testMatch: JOURNEYS,
      use: { browserName: 'chromium' },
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
