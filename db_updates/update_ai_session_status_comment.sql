-- 补充 ai_generation_session 表 status 字段注释，增加 confirmed 状态值
-- 该状态用于标记用户已确认测试点、等待生成用例的中间状态
ALTER TABLE `ai_generation_session`
MODIFY COLUMN `status` VARCHAR(32) NOT NULL DEFAULT 'init'
COMMENT '状态：init|extracting|reviewing|confirmed|generating|completed|failed';
