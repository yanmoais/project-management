-- ============================================================
-- 第一批基础闭环 SQL 迁移脚本
-- 功能：
--   1. ai_generation_session 追加 session_title / owner_user_id / selected_model_id
--   2. 新建 ai_session_message 表
-- 日期：2026-04-17
-- 关联任务：20260417_0000_ai_testcase_ui_enhancement / DEV-BE-001
-- ============================================================

-- 1. ai_generation_session 追加字段
ALTER TABLE ai_generation_session
  ADD COLUMN session_title VARCHAR(256) DEFAULT NULL COMMENT '会话标题（自动生成或用户手动编辑）' AFTER session_code,
  ADD COLUMN owner_user_id BIGINT DEFAULT NULL COMMENT '会话归属用户ID（权限隔离主键）' AFTER create_by,
  ADD COLUMN selected_model_id VARCHAR(128) DEFAULT NULL COMMENT '用户选择的模型标识（全链路透传）' AFTER model_name;

-- 2. 回填 owner_user_id（基于 create_by 与 sys_user 关联）
UPDATE ai_generation_session s
  INNER JOIN sys_user u ON (s.create_by = u.nickname OR s.create_by = u.username)
SET s.owner_user_id = u.user_id
WHERE s.owner_user_id IS NULL;

-- 3. 新建 ai_session_message 表
CREATE TABLE IF NOT EXISTS ai_session_message (
  message_id   BIGINT       NOT NULL AUTO_INCREMENT COMMENT '消息主键',
  session_id   BIGINT       NOT NULL                COMMENT '关联会话ID',
  role         VARCHAR(16)  NOT NULL                COMMENT '消息角色：user / assistant / system',
  content      LONGTEXT     DEFAULT NULL            COMMENT '消息正文内容',
  message_type VARCHAR(32)  NOT NULL DEFAULT 'text' COMMENT '消息类型：text / test-points / generated-cases / system',
  thinking     TEXT         DEFAULT NULL            COMMENT 'AI 思考过程（仅 assistant 角色）',
  input_tokens INT          NOT NULL DEFAULT 0      COMMENT '输入 token 数',
  output_tokens INT         NOT NULL DEFAULT 0      COMMENT '输出 token 数',
  model_name   VARCHAR(64)  DEFAULT NULL            COMMENT '使用的模型名称',
  tool_calls_json JSON      DEFAULT NULL            COMMENT '工具调用记录',
  owner_user_id BIGINT      DEFAULT NULL            COMMENT '归属用户ID（权限隔离）',
  create_by    VARCHAR(64)  DEFAULT NULL            COMMENT '创建人',
  create_time  DATETIME     DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  del_flag     INT          NOT NULL DEFAULT 0      COMMENT '删除标记 0-正常 1-删除',
  PRIMARY KEY (message_id),
  INDEX idx_session_id (session_id),
  INDEX idx_owner_user_id (owner_user_id),
  INDEX idx_create_time (create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci COMMENT='AI 会话消息表';
