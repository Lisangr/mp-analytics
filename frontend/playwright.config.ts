import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: 0,
  workers: 1, // общий демо-стенд — тесты не должны гонять reset параллельно
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost',
    viewport: { width: 1366, height: 900 },
  },
})
