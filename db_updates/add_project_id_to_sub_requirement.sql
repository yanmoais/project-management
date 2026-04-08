-- ============================================================
-- 变更说明：为子需求表 pm_sub_requirement 添加 project_id 字段
-- 目的：子需求需继承父需求的所属项目，以便在子需求弹窗及列表中展示所属项目
-- 执行方式：仅追加，禁止修改或删除本文件
-- 执行时间：请在测试环境验证后，再在生产环境执行
-- ============================================================

ALTER TABLE `pm_sub_requirement`
    ADD COLUMN `project_id` BIGINT NULL COMMENT '所属项目ID（继承自父需求）' AFTER `requirement_id`;

-- 回填历史数据：将已有子需求的 project_id 设置为对应父需求的 project_id
UPDATE `pm_sub_requirement` sr
INNER JOIN `pm_requirement` r ON sr.requirement_id = r.req_id
SET sr.project_id = r.project_id
WHERE sr.project_id IS NULL
  AND sr.requirement_id IS NOT NULL;
