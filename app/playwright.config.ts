import { defineConfig, devices } from '@playwright/test';

// In a cloud agent session, point PW_CHROMIUM_PATH at the pre-installed browser instead of
// running `playwright install`. CI runs `pnpm exec playwright install chromium` and leaves it unset.
const executablePath = process.env.PW_CHROMIUM_PATH || undefined;

export default defineConfig({
  testDir: './tests/e2e',
  outputDir: './test-results/artifacts',
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:5173',
    viewport: { width: 460, height: 720 },
    launchOptions: { executablePath },
    trace: 'off',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 460, height: 720 } } }],
  webServer: {
    command: 'pnpm dev --host 127.0.0.1 --port 5173 --strictPort',
    url: 'http://127.0.0.1:5173',
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
