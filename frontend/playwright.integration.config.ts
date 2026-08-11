import { defineConfig } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const frontendDir = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = path.resolve(frontendDir, '..')

export default defineConfig({
  testDir: './e2e-integration',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: 'line',
  outputDir: 'test-results/integration',
  use: {
    baseURL: 'http://127.0.0.1:4190',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: [
        'uv run --with-requirements backend/requirements.txt',
        'python tools/e2e_backend.py',
        '--port 4191',
        '--database frontend/.e2e-data/integration.db',
      ].join(' '),
      cwd: projectRoot,
      url: 'http://127.0.0.1:4191/api/setup/status',
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: 'ignore',
      stderr: 'pipe',
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 4190 --strictPort',
      cwd: frontendDir,
      env: {
        ...process.env,
        VITE_API_PROXY_TARGET: 'http://127.0.0.1:4191',
      },
      url: 'http://127.0.0.1:4190/setup?token=e2e-setup-token',
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: 'ignore',
      stderr: 'pipe',
    },
  ],
})
