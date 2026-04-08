-- ============================================================
-- 需求状态新增枚举值说明（文档性 SQL，无 DDL 结构变更）
-- 执行时间：2026-03-25
-- 背景：
--   发版计划与需求管理状态联动优化：
--   1. 父需求（pm_requirement.status）新增 ready_for_release（准备上线）、rolled_back（已回滚）
--   2. 子需求（pm_sub_requirement.status）新增 ready_for_release（准备上线）、rolled_back（已回滚）
--
-- 状态字段均为 VARCHAR(50)，无 ENUM 约束，无需 DDL 变更，仅需更新应用层常量。
--
-- 联动逻辑：
--   - 发版计划状态 → in_progress（发版中）:
--       关联的所有子需求状态 → ready_for_release（准备上线）
--   - 发版计划状态 → released（已上线）:
--       关联的所有父需求状态 → completed（已完成），completed_at 写入当前时间
--       关联的所有子需求状态 → online（已上线）
--   - 发版计划执行回滚操作（partial_rollback / full_rollback）:
--       被选中的父需求状态 → rolled_back（已回滚）
--       被选中的子需求状态 → rolled_back（已回滚）
--   - 回滚后新建的回滚版本再次 released（已上线）时，同上联动逻辑。
-- ============================================================

-- =============================================================
-- 表结构分析说明：
--   sys_dict_data 表关键字段：
--     dict_data_id  BIGINT AUTO_INCREMENT  主键
--     dict_id       BIGINT NOT NULL        关联 sys_dict_type.dict_id（整型外键，非字符串）
--     dict_label    VARCHAR(100)           前端展示名称
--     dict_value    VARCHAR(100)           字典值（后端使用的 key）
--     dict_sort     INT                    显示顺序
--     status        TINYINT(1=启用,0=禁用)  注意：整型，非字符串
--
--   sys_dict_type 表初始数据中不含 requirement_status / sub_requirement_status，
--   需先写入字典类型记录，再通过子查询关联 dict_id 写入字典数据。
-- =============================================================

-- 第一步：插入字典类型（若已存在则跳过）
INSERT IGNORE INTO sys_dict_type (dict_name, dict_type, status, remark, create_by, create_time)
VALUES
  ('需求状态',   'requirement_status',     1, '父需求状态枚举', 'system', NOW()),
  ('子需求状态', 'sub_requirement_status', 1, '子需求状态枚举', 'system', NOW());

-- 第二步：插入字典数据（通过子查询关联 dict_id，避免硬编码主键值）
-- 父需求新增状态：准备上线、已回滚
INSERT IGNORE INTO sys_dict_data (dict_id, dict_label, dict_value, dict_sort, status, remark, create_by, create_time)
SELECT dt.dict_id, '准备上线', 'ready_for_release', 11, 1, '发版中时父需求同步置为准备上线', 'system', NOW()
FROM sys_dict_type dt WHERE dt.dict_type = 'requirement_status';

INSERT IGNORE INTO sys_dict_data (dict_id, dict_label, dict_value, dict_sort, status, remark, create_by, create_time)
SELECT dt.dict_id, '已回滚', 'rolled_back', 12, 1, '发版回滚后父需求同步置为已回滚', 'system', NOW()
FROM sys_dict_type dt WHERE dt.dict_type = 'requirement_status';

-- 子需求新增状态：准备上线、已回滚
INSERT IGNORE INTO sys_dict_data (dict_id, dict_label, dict_value, dict_sort, status, remark, create_by, create_time)
SELECT dt.dict_id, '准备上线', 'ready_for_release', 5, 1, '发版中时子需求同步置为准备上线', 'system', NOW()
FROM sys_dict_type dt WHERE dt.dict_type = 'sub_requirement_status';

INSERT IGNORE INTO sys_dict_data (dict_id, dict_label, dict_value, dict_sort, status, remark, create_by, create_time)
SELECT dt.dict_id, '已回滚', 'rolled_back', 6, 1, '发版回滚后子需求同步置为已回滚', 'system', NOW()
FROM sys_dict_type dt WHERE dt.dict_type = 'sub_requirement_status';
