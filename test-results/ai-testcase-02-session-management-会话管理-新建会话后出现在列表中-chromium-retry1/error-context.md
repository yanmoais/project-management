# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: ai-testcase\02-session-management.spec.js >> 会话管理 >> 新建会话后出现在列表中
- Location: e2e\ai-testcase\02-session-management.spec.js:18:3

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: locator('.sidebar-create-btn')
Expected: visible
Timeout: 5000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" with timeout 5000ms
  - waiting for locator('.sidebar-create-btn')

```

# Page snapshot

```yaml
- generic [ref=e4]:
  - complementary [ref=e5]:
    - heading "SparkGame" [level=2] [ref=e7]
    - menubar [ref=e11]:
      - menuitem "工作台" [ref=e12] [cursor=pointer]:
        - img [ref=e14]
        - text: 工作台
      - menuitem "项目管理" [ref=e18] [cursor=pointer]:
        - img [ref=e20]
        - text: 项目管理
      - menuitem "需求管理" [ref=e22] [cursor=pointer]:
        - img [ref=e24]
        - text: 需求管理
      - menuitem "质量管理" [ref=e26]:
        - generic [ref=e27] [cursor=pointer]:
          - img [ref=e29]
          - generic [ref=e32]: 质量管理
          - img [ref=e34]
      - menuitem "测试环境" [ref=e36]:
        - generic [ref=e37] [cursor=pointer]:
          - img [ref=e39]
          - generic [ref=e42]: 测试环境
          - img [ref=e44]
      - menuitem "自动化平台" [ref=e46]:
        - generic [ref=e47] [cursor=pointer]:
          - img [ref=e49]
          - generic [ref=e51]: 自动化平台
          - img [ref=e53]
      - menuitem "系统管理" [ref=e55]:
        - generic [ref=e56] [cursor=pointer]:
          - img [ref=e58]
          - generic [ref=e60]: 系统管理
          - img [ref=e62]
      - menuitem "AI测试用例" [expanded] [ref=e64]:
        - generic [ref=e65] [cursor=pointer]:
          - img [ref=e67]
          - generic [ref=e69]: AI测试用例
          - img [ref=e71]
        - menu [ref=e73]:
          - menuitem "AI用例生成" [ref=e74] [cursor=pointer]:
            - img [ref=e76]
            - text: AI用例生成
          - menuitem "AI知识库" [ref=e78] [cursor=pointer]:
            - img [ref=e80]
            - text: AI知识库
  - generic [ref=e83]:
    - generic [ref=e84]:
      - generic [ref=e85]:
        - img [ref=e87] [cursor=pointer]
        - navigation "面包屑" [ref=e89]:
          - generic [ref=e90]:
            - link "首页" [ref=e91]
            - text: /
          - generic [ref=e92]:
            - link "AI测试用例" [ref=e93]
            - text: /
          - link "AI用例生成" [ref=e95]
      - generic [ref=e96]:
        - img [ref=e100] [cursor=pointer]
        - generic [ref=e104]: Welcome, 蓝国剑
        - button "退出" [ref=e105] [cursor=pointer]:
          - generic [ref=e106]: 退出
    - generic [ref=e112] [cursor=pointer]:
      - generic [ref=e113]: AI用例生成
      - button "关闭此标签" [ref=e114]:
        - img [ref=e116]
    - main [ref=e118]:
      - generic [ref=e121]:
        - complementary [ref=e122]:
          - button "新建对话" [ref=e124] [cursor=pointer]:
            - generic [ref=e125]:
              - img [ref=e127]
              - generic [ref=e129]: 新建对话
          - generic [ref=e132]:
            - img [ref=e135]
            - textbox "筛选对话..." [ref=e137]
          - generic [ref=e139]:
            - img [ref=e141]
            - paragraph [ref=e158]: 暂无会话记录
        - generic [ref=e159]:
          - generic [ref=e160]:
            - generic [ref=e162]:
              - img [ref=e165]
              - heading "有什么可以帮您?" [level=2] [ref=e167]
              - paragraph [ref=e168]: 随时提问、运行命令、浏览文件或管理定制任务。
              - generic [ref=e169]:
                - generic [ref=e170] [cursor=pointer]:
                  - img [ref=e172]
                  - generic [ref=e174]: 分析需求并提取测试点?
                - generic [ref=e175] [cursor=pointer]:
                  - img [ref=e177]
                  - generic [ref=e179]: 生成边界值测试用例?
                - generic [ref=e180] [cursor=pointer]:
                  - img [ref=e182]
                  - generic [ref=e185]: 帮我规划一个测试方案。
            - generic [ref=e186]:
              - textbox "Message Hermes..." [ref=e189]
              - generic [ref=e190]:
                - generic [ref=e191]:
                  - button [ref=e193] [cursor=pointer]:
                    - generic "上传附件" [ref=e194]:
                      - img [ref=e195]
                  - generic "知识库" [ref=e198] [cursor=pointer]:
                    - img [ref=e200]
                    - generic [ref=e202]: 知识库
                    - img [ref=e204]
                  - generic "选择模型" [ref=e206] [cursor=pointer]:
                    - img [ref=e208]
                    - generic [ref=e211]: gpt-5.4-nano
                    - img [ref=e213]
                - generic [ref=e215]:
                  - generic "Context 详情" [ref=e216] [cursor=pointer]:
                    - img [ref=e218]
                  - button [disabled] [ref=e220]:
                    - img [ref=e223]
          - generic [ref=e225]:
            - generic [ref=e226]:
              - generic [ref=e227]:
                - img [ref=e229]
                - text: AI 认知背景增强
              - generic [ref=e232]: 选填
            - generic [ref=e234]:
              - generic [ref=e235]:
                - generic [ref=e236]:
                  - img [ref=e238]
                  - text: 项目（可选）
                - generic [ref=e243]:
                  - generic [ref=e244]:
                    - combobox [ref=e246]
                    - generic [ref=e247]: 可不选，用于筛选关联数据
                  - img [ref=e250] [cursor=pointer]
              - generic [ref=e252]:
                - generic [ref=e253]:
                  - img [ref=e255]
                  - text: 知识库参考
                - generic [ref=e258]:
                  - button "需求文档" [ref=e260] [cursor=pointer]:
                    - generic [ref=e262]:
                      - img [ref=e264]
                      - text: 需求文档
                    - img [ref=e267]
                  - button "接口文档" [ref=e270] [cursor=pointer]:
                    - generic [ref=e272]:
                      - img [ref=e274]
                      - text: 接口文档
                    - img [ref=e278]
                  - button "测试用例" [ref=e281] [cursor=pointer]:
                    - generic [ref=e283]:
                      - img [ref=e285]
                      - text: 测试用例
                    - img [ref=e288]
                  - button "缺陷记录" [ref=e291] [cursor=pointer]:
                    - generic [ref=e293]:
                      - img [ref=e295]
                      - text: 缺陷记录
                    - img [ref=e298]
                  - button "规范文档" [ref=e301] [cursor=pointer]:
                    - generic [ref=e303]:
                      - img [ref=e305]
                      - text: 规范文档
                    - img [ref=e309]
              - generic [ref=e311]:
                - generic [ref=e312]:
                  - generic [ref=e313]:
                    - img [ref=e315]
                    - text: 关联需求
                  - generic [ref=e319]:
                    - combobox [ref=e321]
                    - generic [ref=e322]: 搜索并选择需求
                - generic [ref=e323]:
                  - generic [ref=e324]:
                    - img [ref=e326]
                    - text: 关联缺陷
                  - generic [ref=e330]:
                    - combobox [ref=e332]
                    - generic [ref=e333]: 搜索缺陷
              - generic [ref=e334]:
                - generic [ref=e335]:
                  - img [ref=e337]
                  - text: 参考历史用例
                - generic [ref=e340]:
                  - generic [ref=e341]:
                    - combobox [ref=e343]
                    - generic [ref=e344]: 搜索历史用例
                  - img [ref=e347] [cursor=pointer]
            - img [ref=e351] [cursor=pointer]
```

# Test source

```ts
  1  | /**
  2  |  * AI 测试用例生成平台 — 会话管理回归
  3  |  * 覆盖场景：
  4  |  *   1. 创建新会话
  5  |  *   2. 会话列表中显示新建会话
  6  |  *   3. 切换会话后详情加载
  7  |  *   4. 刷新恢复当前会话
  8  |  *   5. 删除会话
  9  |  */
  10 | import { test, expect } from '../fixtures/auth.fixture.js'
  11 | 
  12 | test.describe('会话管理', () => {
  13 |   test.beforeEach(async ({ authedPage }) => {
  14 |     await authedPage.goto('/ai-testcase/generate')
  15 |     await authedPage.waitForLoadState('networkidle')
  16 |   })
  17 | 
  18 |   test('新建会话后出现在列表中', async ({ authedPage }) => {
  19 |     /* 点击侧边栏新建会话按钮 */
  20 |     const createBtn = authedPage.locator('.sidebar-create-btn')
> 21 |     await expect(createBtn).toBeVisible({ timeout: 5_000 })
     |                             ^ Error: expect(locator).toBeVisible() failed
  22 |     await createBtn.click()
  23 | 
  24 |     /* 验证当前会话和历史列表已刷新 */
  25 |     await expect(authedPage.locator('.header-session-code')).toBeVisible({ timeout: 10_000 })
  26 |     await expect(authedPage.locator('.session-item.is-active').first()).toBeVisible({ timeout: 10_000 })
  27 |   })
  28 | 
  29 |   test('刷新页面后恢复当前会话', async ({ authedPage }) => {
  30 |     /* 选择第一个会话 */
  31 |     const firstSession = authedPage.locator('.session-item, .session-list-item').first()
  32 |     if (await firstSession.isVisible()) {
  33 |       await firstSession.click()
  34 |       await authedPage.waitForTimeout(1000)
  35 | 
  36 |       /* 记录会话编号 */
  37 |       const sessionCode = await authedPage.locator('.header-session-code, .session-code').first().textContent()
  38 | 
  39 |       /* 刷新页面 */
  40 |       await authedPage.reload({ waitUntil: 'networkidle' })
  41 |       await authedPage.waitForTimeout(2000)
  42 | 
  43 |       /* 验证会话恢复 */
  44 |       if (sessionCode) {
  45 |         const restoredCode = authedPage.locator(`:text("${sessionCode.trim()}")`)
  46 |         await expect(restoredCode).toBeVisible({ timeout: 10_000 })
  47 |       }
  48 |     }
  49 |   })
  50 | })
  51 | 
```