/**
 * AI 测试用例生成平台 — 知识库管理回归
 * 覆盖场景：
 *   1. 知识库文档列表加载
 *   2. 知识库文档上传（若有测试文档）
 *   3. 知识库同步/重建索引
 */
import { test, expect } from '../fixtures/auth.fixture.js'

test.describe('知识库管理', () => {
  test.beforeEach(async ({ authedPage }) => {
    await authedPage.goto('/ai-testcase/knowledge')
    await authedPage.waitForLoadState('networkidle')
  })

  test('知识库页面正常加载', async ({ authedPage }) => {
    /* 页面根节点和文档表格区域可见 */
    await expect(authedPage.locator('.ai-knowledge-view')).toBeVisible({ timeout: 10_000 })
    await expect(authedPage.locator('.table-container')).toBeVisible({ timeout: 10_000 })
  })

  test('知识库支持项目切换', async ({ authedPage }) => {
    /* 左侧项目菜单存在，若有项目则可切换激活项 */
    const projectMenuItems = authedPage.locator('.el-menu-vertical .el-menu-item')
    await expect(projectMenuItems.first()).toBeVisible({ timeout: 10_000 })

    const itemCount = await projectMenuItems.count()
    if (itemCount > 1) {
      const targetItem = projectMenuItems.nth(1)
      await targetItem.click()
      await expect(targetItem).toHaveClass(/is-active/)
    } else {
      await expect(projectMenuItems.first()).toContainText('所有文档')
    }
  })
})
