// @ts-check
/**
 * Playwright 端到端测试配置
 * 覆盖 AI 测试用例生成平台的浏览器回归场景
 */
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  /* 测试目录 */
  testDir: './e2e',
  /* 全局超时 60 秒 */
  timeout: 60_000,
  /* 断言超时 */
  expect: { timeout: 10_000 },
  /* 重试次数 */
  retries: 1,
  /* 并行度 */
  workers: 1,
  /* 测试报告 */
  reporter: [['html', { open: 'never' }]],

  use: {
    /* 基准 URL（对应 Vite 开发服务地址） */
    baseURL: 'http://127.0.0.1:5173',
    /* 截图仅在失败时捕获 */
    screenshot: 'only-on-failure',
    /* 录屏保留失败用例 */
    video: 'retain-on-failure',
    /* 跟踪保留失败用例 */
    trace: 'retain-on-failure',
  },

  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],

  /* 自动拉起前后端服务 */
  webServer: [
    {
      command: 'python -m uvicorn backend_fastapi.main:app --host 127.0.0.1 --port 5000',
      port: 5000,
      reuseExistingServer: true,
      timeout: 30_000,
    },
    {
      command: 'npm run dev',
      port: 5173,
      reuseExistingServer: true,
      timeout: 30_000,
    },
  ],
})
