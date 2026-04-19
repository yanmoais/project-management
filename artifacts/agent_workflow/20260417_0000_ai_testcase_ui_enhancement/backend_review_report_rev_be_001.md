## 后端代码审查报告

### 审查范围
- 协作看板：artifacts/agent_workflow/20260417_0000_ai_testcase_ui_enhancement/workflow_board.md
- 对应 PRD：MD/AITestCaseView页面增强_PRD.md
- 审查文件：db_updates/add_session_title_owner_and_message_table.sql、db_updates/add_custom_model_config_table.sql、backend_fastapi/core/config.py、backend_fastapi/models/ai_testcase_models.py、backend_fastapi/routes/AITestCase/schemas.py、backend_fastapi/routes/AITestCase/AIGeneration_Router.py、backend_fastapi/services/AITestCase/ai_testcase_service.py、backend_fastapi/services/AITestCase/custom_model_service.py、backend_fastapi/main.py

### 通过项列表
- `backend_fastapi/core/config.py` 已通过 Apollo 注入新增 `CUSTOM_MODEL_ENCRYPT_KEY`，未发现硬编码敏感信息。
- `backend_fastapi/main.py` 已注册 AI 测试用例路由，主应用层不存在漏注册问题。
- 自定义模型密钥存储链路使用 `AESGCM`，满足 AES-256-GCM 加密要求。
- 路由层的 `models/custom-list`、`models/custom/{config_id}`、`models/available` 路径顺序不存在静态路由被动态路由抢占的问题。

### 问题与修复清单
| 序号 | 文件 | 问题描述 | 严重级别 | 修复状态 |
|------|------|---------|---------|---------|
| 1 | backend_fastapi/services/AITestCase/ai_testcase_service.py；backend_fastapi/routes/AITestCase/AIGeneration_Router.py | 会话列表、上下文更新、SSE 生成、测试点查询、消息读取等多处仍可绕过 `owner_user_id`，仅凭 `session_id` 即可跨用户读写会话 | 高 | 已修复 |
| 2 | backend_fastapi/services/AITestCase/ai_testcase_service.py；backend_fastapi/models/ai_testcase_models.py | `ai_session_message.message_type` 实际写入 `extract/generate/chat`，与 PRD/DDL 定义的 `text/test-points/generated-cases/system` 不一致，且消息正文 ORM 类型未对齐 LONGTEXT | 中 | 已修复 |
| 3 | backend_fastapi/services/AITestCase/custom_model_service.py；backend_fastapi/models/ai_testcase_models.py | 自定义模型列表返回的 `api_key_masked` 基于密文片段生成，既不符合 PRD 脱敏示例，也会泄露密文特征；同时缺少 URL 规范校验 | 中 | 已修复 |
| 4 | backend_fastapi/services/AITestCase/ai_testcase_service.py | Token 统计未读取自定义模型的 `max_context_length`，选择自定义模型时 `context_window.max_tokens` 会回退到系统默认值 | 中 | 已修复 |
| 5 | db_updates/add_session_title_owner_and_message_table.sql；db_updates/add_custom_model_config_table.sql | `owner_user_id` 回填使用 `nickname OR username` 存在昵称重名串权风险，且 `ai_custom_model_config.owner_user_id` 类型与 `sys_user.user_id` 不一致 | 高 | 已通过追加补丁 SQL 修复 |

### 补全内容
| 序号 | 文件 | 补全内容 | 补全原因 |
|------|------|---------|---------|
| 1 | backend_fastapi/services/AITestCase/ai_testcase_service.py | 新增统一会话权限判断与兼容旧数据的过滤逻辑，并将其接入列表、详情、上下文更新、测试点、用例生成、会话消息、标题更新、删除等链路 | 收敛跨用户读写风险，确保 `owner_user_id` 真正生效 |
| 2 | backend_fastapi/services/AITestCase/custom_model_service.py | 新增 API Base URL 规范校验、空白字符校验、真实明文脱敏掩码生成、32 字节明文密钥兼容解析 | 完成安全设计闭环，避免伪脱敏和错误密钥解析 |
| 3 | backend_fastapi/models/ai_testcase_models.py | 将消息正文映射调整为 LONGTEXT，并将自定义模型 `owner_user_id` 调整为 BigInteger | 让 ORM 与 SQL 结构 1:1 对齐 |
| 4 | db_updates/zz_20260417_fix_ai_testcase_owner_user_id_consistency.sql | 追加补丁迁移：修正 `owner_user_id` 类型、按“用户名优先 + 唯一昵称兜底”重算归属、同步消息表归属字段 | 遵守 SQL 追加原则，不直接改历史迁移脚本 |

### 剩余风险
- 新增补丁 SQL 尚未执行，历史数据修复效果需要在测试环境实际验证。
- 本轮未执行全链路回归测试，SSE 流式生成、历史消息回显和自定义模型 CRUD 仍需测试工程师复验。
- 旧会话若 `create_by` 既非用户名也无法唯一映射昵称，补丁 SQL 会保留 `owner_user_id = NULL`，需要后续结合业务数据补录。

### 审查结论
- 结论：有条件通过
- 说明：代码级缺陷已完成修复，字段映射、权限校验、加密脱敏和路由注册已收敛；但新增补丁 SQL 尚未执行，且尚未完成测试阶段验证，需进入测试工程师全链路复验后再转最终验收。