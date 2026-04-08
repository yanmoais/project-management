-- ============================================================
-- 新增 started_at（实际开始时间）字段
-- 说明：记录需求/子需求/任务第一次从"未开始"扭转到其它状态的时间
-- 三张表统一追加，与 completed_at（实际完成时间）对齐
-- 日期：2026-03-26
-- ============================================================

-- 父需求表
ALTER TABLE pm_requirement ADD COLUMN started_at DATETIME DEFAULT NULL COMMENT '实际开始时间' AFTER completed_at;

-- 子需求表
ALTER TABLE pm_sub_requirement ADD COLUMN started_at DATETIME DEFAULT NULL COMMENT '实际开始时间' AFTER completed_at;

-- 子任务表
ALTER TABLE pm_task ADD COLUMN started_at DATETIME DEFAULT NULL COMMENT '实际开始时间' AFTER completed_at;
