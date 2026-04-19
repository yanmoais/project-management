# 多 Agent 编排迁移部署教程

## 1. 这份迁移包里有什么

本迁移包用于把当前工作区已经跑通的一套多 Agent 编排能力迁移到另一个项目中。

包含目录如下：

```text
agent_portable_bundle_20260414/
├── .github/
│   ├── agents/
│   │   ├── project-coordinator.agent.md
│   │   ├── product-manager.agent.md
│   │   ├── prd-reviewer.agent.md
│   │   ├── frontend-dev.agent.md
│   │   ├── backend-dev.agent.md
│   │   ├── backend-reviewer.agent.md
│   │   ├── test-engineer.agent.md
│   │   └── acceptance-pm.agent.md
│   ├── coordination/
│   │   ├── AGENT_HANDOFF_PROTOCOL.md
│   │   └── WORKFLOW_BOARD_TEMPLATE.md
│   ├── instructions/
│   │   ├── backend.instructions.md
│   │   └── frontend.instructions.md
│   └── copilot-instructions.md
└── .vscode/
    └── settings.json
```

## 2. 各文件作用

### 2.1 Agent 定义

- `.github/agents/project-coordinator.agent.md`
  - 唯一主控入口。
  - 负责建板、派工、阶段汇总、终审包整理。
- `.github/agents/product-manager.agent.md`
  - 需求分析、PRD 产出。
- `.github/agents/prd-reviewer.agent.md`
  - PRD 审查与补全。
- `.github/agents/frontend-dev.agent.md`
  - 前端实现与前端缺陷修复。
- `.github/agents/backend-dev.agent.md`
  - 后端实现与后端缺陷修复。
- `.github/agents/backend-reviewer.agent.md`
  - 后端代码审查与逻辑补全。
- `.github/agents/test-engineer.agent.md`
  - 测试、缺陷派发、复验。
- `.github/agents/acceptance-pm.agent.md`
  - 最终验收与上线建议。

### 2.2 协作协议

- `.github/coordination/AGENT_HANDOFF_PROTOCOL.md`
  - 统一交接包、统一回传格式、统一通知状态、统一可观测字段。
- `.github/coordination/WORKFLOW_BOARD_TEMPLATE.md`
  - 协作看板模板。
  - 定义“当前活跃角色、当前执行通知、开始时间、预期回传物、角色说明卡”等结构。

### 2.3 工作区级规则

- `.github/copilot-instructions.md`
  - 整个项目的总规则。
  - 限定语言、技术栈、质量红线、多 Agent 终审规则。
- `.github/instructions/backend.instructions.md`
  - 只对 `backend_fastapi/**` 生效的后端规则。
- `.github/instructions/frontend.instructions.md`
  - 只对 `src/**` 生效的前端规则。

### 2.4 VS Code 设置

- `.vscode/settings.json`
  - 当前只开启了一个关键设置：

```json
{
  "chat.subagents.allowInvocationsFromSubagents": true
}
```

这个设置必须保留，否则“项目协调员”作为子 Agent 时，不能继续派发下一层角色。

## 3. 迁移到另一个项目的推荐方式

### 第一步：复制目录

把本迁移包中的以下目录，按原结构复制到目标项目根目录：

1. `.github/agents/`
2. `.github/coordination/`
3. `.github/instructions/`
4. `.github/copilot-instructions.md`
5. `.vscode/settings.json`

要求：

1. 保持目录层级不变。
2. `AGENT_HANDOFF_PROTOCOL.md` 不要放进 `.github/agents/`，必须放在 `.github/coordination/`。
3. 如果目标项目已经有 `.github/copilot-instructions.md` 或 `.vscode/settings.json`，不要直接覆盖，应该做内容合并。

### 第二步：按目标项目改写总规则

重点改 `.github/copilot-instructions.md`。

当前版本绑定了本项目的技术栈和目录结构，例如：

1. FastAPI
2. Vue3 + Element Plus
3. `backend_fastapi/`
4. `src/`
5. `db_updates/`

如果目标项目不是这一套结构，必须先改这里，否则 Agent 会按旧项目规则误判。

### 第三步：按目标项目改写目录级 instructions

重点改这两个文件：

1. `.github/instructions/backend.instructions.md`
2. `.github/instructions/frontend.instructions.md`

需要检查两件事：

1. `applyTo` 路径是否还是目标项目真实路径。
2. 规则描述是否仍然符合目标项目架构。

例如：

- 如果后端不再叫 `backend_fastapi/`，要改 `applyTo`。
- 如果前端不再叫 `src/`，也要改 `applyTo`。
- 如果目标项目不是 Vue3 + Element Plus，这些规则不能直接保留。

### 第四步：按目标项目改写角色说明

重点检查 8 个 Agent 文件里这些内容：

1. `description`
2. `tools`
3. `agents`
4. `model`
5. `argument-hint`
6. 正文里的目录路径、技术栈、角色职责

尤其要重点改：

#### 项目协调员

必须确认以下内容仍然成立：

1. 仍然由它作为唯一主控入口。
2. 仍然采用协作看板模式。
3. 仍然要求阶段确认。
4. 仍然要求终审包机制。

#### 前端开发 / 后端开发 / 测试工程师 / 验收产品

必须确认以下内容是否匹配目标项目：

1. 实际目录结构。
2. 实际构建与验证方式。
3. 实际测试方式。
4. 实际验收标准。
5. 如果这些角色只希望被“项目协调员”调度而不想出现在用户选择器中，应保留 `user-invocable: false`，但**不要**写 `disable-model-invocation: true`；否则父级 Agent 也无法真正调起它们。

### 第五步：确保 VS Code 环境支持

目标项目所在机器需要满足：

1. VS Code 已安装 GitHub Copilot Chat。
2. 当前版本支持自定义 Agent 和子 Agent。
3. 目标工作区能读取 `.github/agents/*.agent.md`。
4. 目标工作区启用了 `.vscode/settings.json` 中的嵌套子 Agent 设置。

### 第六步：做最小冒烟验证

迁移完成后，不要直接上复杂需求，先做一个最小冒烟。

建议顺序：

1. 直接选择“项目协调员”作为主会话 Agent。
2. 给一个只做设计的任务，例如：
   - 为某个小功能产出 PRD，不进入开发阶段。
3. 检查是否生成协作看板。
4. 检查是否能派发“资深产品经理”和“PRD审查员”。
5. 检查看板中是否出现：
   - 当前活跃角色
   - 当前执行通知
   - 开始时间
   - 预期回传物
6. 再做一个最小开发任务，验证：
   - 项目协调员 → 后端开发
   - 后端开发 → 后端代码审查
7. 最后再测：
   - 测试工程师 → 前端开发 / 后端开发 缺陷回环

## 4. 当前这套体系的核心设计原则

迁移时不要只复制文件，更要保留下面这些原则：

1. 唯一主控入口：由“项目协调员”统一调度，其他角色不直接对外承担主控。
2. 单一事实来源：完整进度不靠聊天正文，而是靠协作看板。
3. 白名单短链：只允许少数必要的角色直连，其余都走看板和协调员。
4. 先写板再说话：派工前先更新看板，阶段摘要前也先更新看板。
5. 主对话 Agent 终审：子 Agent 结束不等于任务完成，主对话 Agent 必须最终复核。
6. 可观测性优先：每轮都要能看见当前活跃角色、执行通知和预期回传物。

## 5. 不建议直接照搬的内容

以下内容属于强项目绑定项，迁移时必须复核：

1. FastAPI、Vue3、Element Plus、Tauri、shared-brain、`.monitor/` 等技术栈与持久化边界表述。
2. `backend_fastapi/`、`src/`、`src/src/`、`docs/design/`、`db_updates/` 等目录名。
3. 模型字段、JSON 结构、路由组织、配置文件路径。
4. 测试工程师里的 Playwright 配置、`src/e2e/` 回归方式、浏览器回归任务约定。
5. 验收产品中的上线标准和通过条件。

## 6. 常见坑

### 6.1 项目协调员能做事，但不会继续派工

通常是以下原因：

1. `.vscode/settings.json` 里没有开启 `chat.subagents.allowInvocationsFromSubagents`。
2. 主对话 Agent 没有真正选用“项目协调员”作为主控入口。
3. 目标项目把协议文件放进了 `.github/agents/`，导致识别混乱。
4. 工作角色误写了 `disable-model-invocation: true`，结果只能被提及，不能被父级 Agent 真正调用。
5. Agent 的 `model` 填了当前环境里不存在的展示名，导致子 Agent 回退到主会话当前模型，看起来像“派工了但都在用同一个模型”。

### 6.4 子 Agent 总是回退到主会话模型

通常是以下原因：

1. `model` 填的是历史展示名或不存在的预览名，而不是当前模型选择器真实可用的名称。
2. 只写单个模型，未提供可回退候选，目标机器缺少该模型时会直接落回主会话模型。
3. 迁移后没有重新核对工作区 Agent 文件里的模型名是否与当前 VS Code 环境一致。

推荐做法：

1. 优先使用当前环境已知可用的真实模型名。
2. 用数组形式提供 2 到 4 个候选模型，至少保留一个稳定回退。
3. 如果用户明确指定某角色模型，主对话 Agent 不得私自改成别的模型名后再收口宣称“已按配置运行”。

### 6.2 看起来很多子 Agent 一直在运行

这通常不是常驻待机，而是聊天界面保留了历史子 Agent 调用记录。
真正的当前状态要看协作看板，而不是只看聊天折叠条目。

### 6.3 看板和聊天摘要不一致

一般是因为有人违反了“先更新看板，再发摘要”的规则。
迁移后如果发现这个问题，优先检查项目协调员和工作角色是否都按模板执行。

## 7. 推荐落地顺序

如果你要把这套体系迁移到新项目，建议按下面顺序落地：

1. 先落 `.github/coordination/` 和 `.vscode/settings.json`
2. 再落 `.github/agents/project-coordinator.agent.md`
3. 再落 7 个工作角色 Agent
4. 再按项目实际情况改 `.github/copilot-instructions.md`
5. 最后改 `.github/instructions/*.md`

## 8. 迁移后的验收标准

迁移完成后，至少满足以下标准才算成功：

1. “项目协调员”能作为唯一主控入口运行。
2. 能成功创建协作看板。
3. 能成功更新当前活跃角色和执行通知。
4. 至少一条白名单短链能跑通。
5. 工作角色回传后，不会直接被误判为最终完成。
6. 主对话 Agent 能根据看板做最终复核。

## 9. 你现在可以直接拿走的东西

如果你要快速迁移，直接拿这份 bundle 即可。

建议在目标项目里先开一个单独分支或单独工作区，先做冒烟验证，再并入正式项目。