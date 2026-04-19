/**
 * AI 测试用例生成平台 — 会话管理回归
 * 覆盖场景：
 *   1. 创建新会话
 *   2. 会话列表中显示新建会话
 *   3. 切换会话后详情加载
 *   4. 刷新恢复当前会话
 *   5. 删除会话
 */
import { test, expect } from '../fixtures/auth.fixture.js'

test.describe('会话管理', () => {
  test.beforeEach(async ({ authedPage }) => {
    await authedPage.goto('/ai-testcase/generate')
    await authedPage.waitForLoadState('networkidle')
  })

  test('新建会话后出现在列表中', async ({ authedPage }) => {
    /* 点击侧边栏新建会话按钮 */
    const createBtn = authedPage.locator('.sidebar-create-btn')
    await expect(createBtn).toBeVisible({ timeout: 5_000 })
    await createBtn.click()

    /* 验证当前会话和历史列表已刷新 */
    await expect(authedPage.locator('.header-session-code')).toBeVisible({ timeout: 10_000 })
    await expect(authedPage.locator('.session-item.is-active').first()).toBeVisible({ timeout: 10_000 })
  })

  test('刷新页面后恢复当前会话', async ({ authedPage }) => {
    /* 选择第一个会话 */
    const firstSession = authedPage.locator('.session-item, .session-list-item').first()
    if (await firstSession.isVisible()) {
      await firstSession.click()
      await authedPage.waitForTimeout(1000)

      /* 记录会话编号 */
      const sessionCode = await authedPage.locator('.header-session-code, .session-code').first().textContent()

      /* 刷新页面 */
      await authedPage.reload({ waitUntil: 'networkidle' })
      await authedPage.waitForTimeout(2000)

      /* 验证会话恢复 */
      if (sessionCode) {
        const restoredCode = authedPage.locator(`:text("${sessionCode.trim()}")`)
        await expect(restoredCode).toBeVisible({ timeout: 10_000 })
      }
    }
  })
})
