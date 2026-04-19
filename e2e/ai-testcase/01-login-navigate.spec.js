/**
 * AI 测试用例生成平台 — 登录与页面访问回归
 * 覆盖场景：
 *   1. 登录成功后跳转到工作台
 *   2. 导航到 AI 测试用例生成页面
 *   3. 导航到知识库管理页面
 */
import { test, expect } from '../fixtures/auth.fixture.js'

test.describe('登录与导航', () => {
  test('登录成功跳转到工作台', async ({ authedPage }) => {
    await expect(authedPage).toHaveURL(/\/workbench/)
  })

  test('可访问 AI 测试用例生成页面', async ({ authedPage }) => {
    await authedPage.goto('/ai-testcase/generate')
    await authedPage.waitForLoadState('networkidle')

    /* 页面根节点与新建会话入口存在 */
    await expect(authedPage).toHaveURL(/\/ai-testcase\/generate/)
    await expect(authedPage.locator('.ai-testcase-view')).toBeVisible({ timeout: 10_000 })
    await expect(authedPage.locator('.sidebar-create-btn')).toBeVisible({ timeout: 10_000 })
  })

  test('可访问知识库管理页面', async ({ authedPage }) => {
    await authedPage.goto('/ai-testcase/knowledge')
    await authedPage.waitForLoadState('networkidle')

    /* 知识库页面根节点与文档列表区域可见 */
    await expect(authedPage).toHaveURL(/\/ai-testcase\/knowledge/)
    await expect(authedPage.locator('.ai-knowledge-view')).toBeVisible({ timeout: 10_000 })
    await expect(authedPage.locator('.table-container')).toBeVisible({ timeout: 10_000 })
  })
})
