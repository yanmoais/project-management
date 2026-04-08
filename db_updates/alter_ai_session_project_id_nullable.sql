-- AI 生成会话表：将 project_id 改为可选字段（允许 NULL）
-- 允许用户在不选择项目的情况下创建会话
ALTER TABLE ai_generation_session MODIFY COLUMN project_id BIGINT NULL COMMENT '关联项目ID（可选）';
