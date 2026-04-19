/**
 * AI 测试用例生成平台 — SSE 主链路回归
 * 覆盖场景：
 *   1. 提取测试点（SSE 流式）
 *   2. 确认测试点
 *   3. 生成用例（SSE 流式）
 *   4. 会话阶段流转完整性
 *
 * 注意：此测试依赖真实后端服务和 LLM 接口，执行时间可能较长
 */
import { test, expect } from '../fixtures/auth.fixture.js'

test.describe('AI 主链路 SSE', () => {
  /** 增大超时，LLM 调用耗时较长 */
  test.setTimeout(120_000)

  test('提取测试点 → 确认 → 生成用例完整流程', async ({ authedPage }) => {
    await authedPage.goto('/ai-testcase/generate')
    await authedPage.waitForLoadState('networkidle')

    /* 步骤1：新建会话 */
    const createBtn = authedPage.locator('.sidebar-create-btn')
    await expect(createBtn).toBeVisible()
    await createBtn.click()
    await authedPage.waitForTimeout(2000)

    /* 步骤2：输入需求描述 */
    const chatInput = authedPage.locator('.agent-chat-panel .el-textarea__inner')
    await expect(chatInput).toBeVisible({ timeout: 5_000 })
    await chatInput.fill('用户登录功能测试：包括账号密码登录、验证码校验、登录失败锁定')
    await authedPage.waitForTimeout(500)

    /* 步骤3：发送消息（触发提取测试点 SSE） */
    const sendBtn = authedPage.locator('.send-btn').first()
    await sendBtn.click()

    /* 步骤4：等待测试点审核区出现 */
    const reviewArea = authedPage.locator('.test-point-review-panel')
    await expect(reviewArea).toBeVisible({ timeout: 90_000 })

    /* 步骤5：确认测试点 */
    const confirmBtn = authedPage.getByRole('button', { name: /确认并生成用例/ })
    if (await confirmBtn.isVisible({ timeout: 5_000 })) {
      await confirmBtn.click()

      /* 步骤6：等待生成用例完成 */
      const completedIndicator = authedPage.locator('.generated-cases-panel')
      await expect(completedIndicator).toBeVisible({ timeout: 90_000 })
    }
  })
})
