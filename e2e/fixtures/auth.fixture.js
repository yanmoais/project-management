/**
 * E2E 全局 fixture：登录并注入 token
 * 所有测试用例通过此 fixture 获取已鉴权的 page
 */
import { test as base, expect } from '@playwright/test'

/** 扩展 fixture：自动完成登录 */
export const test = base.extend({
  /** 已登录页面，所有用例共享 */
  authedPage: async ({ page }, use) => {
    const injectedToken = process.env.E2E_TOKEN

    if (injectedToken) {
      /* 预注入鉴权令牌，避免依赖固定测试口令 */
      await page.addInitScript((token) => {
        window.localStorage.setItem('token', token)
      }, injectedToken)

      await page.goto('/workbench', { waitUntil: 'networkidle' })
      await page.waitForURL('**/workbench', { timeout: 15_000 })

      const token = await page.evaluate(() => localStorage.getItem('token'))
      expect(token).toBeTruthy()

      await use(page)
      return
    }

    /* 进入登录页 */
    await page.goto('/login', { waitUntil: 'networkidle' })

    /* 填写登录信息 */
    const emailInput = page.locator('#login-email input, #login-email')
    const pwdInput = page.locator('#login-password input, #login-password')

    await emailInput.fill(process.env.E2E_USER || 'admin@test.com')
    await pwdInput.fill(process.env.E2E_PASS || 'admin123')

    /* 点击登录 */
    await page.locator('#login-button').click()

    /* 等待跳转到工作台 */
    await page.waitForURL('**/workbench', { timeout: 15_000 })

    /* 确认 token 写入 */
    const token = await page.evaluate(() => localStorage.getItem('token'))
    expect(token).toBeTruthy()

    await use(page)
  },
})

export { expect }
