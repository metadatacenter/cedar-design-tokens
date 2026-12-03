import { defineConfig, devices } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

// macOS 27 refuses Firefox its Application Support folder unless the app that started the run
// has been granted access, and Firefox then exits with "Could not find profile folder". On macOS
// it gets a home folder of its own; the profile Playwright gives it is unchanged. Firefox marks
// the Downloads and Library folders it creates there undeletable, so the home is a fixed folder
// beside Playwright's browser cache, never one a build's temporary directory would remove.
const firefoxHome = join(homedir(), 'Library', 'Caches', 'playwright-firefox-home');
if (process.platform === 'darwin') mkdirSync(firefoxHome, { recursive: true });
const firefoxLaunch = process.platform === 'darwin' ? { env: { ...process.env, CFFIXED_USER_HOME: firefoxHome } } : {};

// The shared layout checks run against small fixture pages, each built to produce one finding or none.
export default defineConfig({
  testDir: './test/browser',
  fullyParallel: true,
  // A build that runs several suites at once grants each a share of its workers.
  workers: process.env.CEDAR_TEST_WORKERS ? Number(process.env.CEDAR_TEST_WORKERS) : undefined,
  forbidOnly: !!process.env.CI,
  reporter: [
    [process.env.CI ? 'line' : 'list'],
    ['json', { outputFile: `test-reports/cedar-playwright-${process.pid}.json` }],
  ],
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'], launchOptions: firefoxLaunch } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
  ],
});
