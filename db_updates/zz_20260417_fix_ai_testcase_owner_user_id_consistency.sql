-- ============================================================
-- AI 测试用例页面增强补丁 SQL
-- 功能：
--   1. 修正 ai_custom_model_config.owner_user_id 类型与 sys_user.user_id 保持一致
--   2. 以“用户名优先、唯一昵称兜底”的方式重算 ai_generation_session.owner_user_id
--   3. 同步 ai_session_message.owner_user_id，收敛旧数据串权风险
-- 执行顺序：需在 add_session_title_owner_and_message_table.sql 与 add_custom_model_config_table.sql 之后执行
-- 日期：2026-04-17
-- 关联任务：20260417_0000_ai_testcase_ui_enhancement / REV-BE-001
-- ============================================================

ALTER TABLE ai_custom_model_config
  MODIFY COLUMN owner_user_id BIGINT NOT NULL COMMENT '归属用户ID（权限隔离主键）';

-- 1. 对昵称重名且不存在用户名精确匹配的旧会话，先清空歧义 owner_user_id
UPDATE ai_generation_session s
LEFT JOIN sys_user u_name ON u_name.username = s.create_by
JOIN (
  SELECT nickname
  FROM sys_user
  WHERE nickname IS NOT NULL AND nickname <> ''
  GROUP BY nickname
  HAVING COUNT(*) > 1
) dup ON dup.nickname = s.create_by
SET s.owner_user_id = NULL
WHERE s.del_flag = 0
  AND u_name.user_id IS NULL;

-- 2. 用户名精确匹配优先回填
UPDATE ai_generation_session s
JOIN sys_user u ON u.username = s.create_by
SET s.owner_user_id = u.user_id
WHERE s.del_flag = 0;

-- 3. 仅在昵称唯一时才用昵称兜底回填
UPDATE ai_generation_session s
JOIN (
  SELECT nickname, MIN(user_id) AS user_id
  FROM sys_user
  WHERE nickname IS NOT NULL AND nickname <> ''
  GROUP BY nickname
  HAVING COUNT(*) = 1
) uniq ON uniq.nickname = s.create_by
SET s.owner_user_id = uniq.user_id
WHERE s.del_flag = 0
  AND s.owner_user_id IS NULL;

-- 4. 同步历史消息归属字段，确保消息读取与 Token 聚合校验一致
UPDATE ai_session_message m
JOIN ai_generation_session s ON s.session_id = m.session_id
SET m.owner_user_id = s.owner_user_id
WHERE m.del_flag = 0
  AND (
    m.owner_user_id IS NULL
    OR m.owner_user_id <> s.owner_user_id
  );