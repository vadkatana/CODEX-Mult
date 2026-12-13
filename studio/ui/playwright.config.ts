import { defineConfig } from '@playwright/test'

const baseURL = 'http://127.0.0.1:7866'
const record = process.env.STUDIO_RECORD === '1'
export default defineConfig({
  testDir: 'tests',
  workers: 1,
  timeout: process.env.STUDIO_REAL === '1' ? 600000 : 60000,
  use: {
    baseURL,
    actionTimeout: 10000,
    viewport: { width: 1440, height: 900 },
    launchOptions: { executablePath: process.env.STUDIO_CHROMIUM, slowMo: record ? 220 : 0 },
    screenshot: 'only-on-failure',
    video: record ? { mode: 'on', size: { width: 1440, height: 900 } } : 'off',
  },
  webServer: {
    command: 'python -B -m studio --no-browser --port 7866',
    cwd: '../..',
    url: baseURL + '/api/health',
    env: { TOON_STUDIO_LIBRARY: 'e2e_' + Date.now() },
    reuseExistingServer: false,
  },
})
