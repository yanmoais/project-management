-- =====================================================
-- 人员字段多选支持 DDL 变更
-- 新增 _ids VARCHAR(500) 列存储 JSON 数组
-- 保留原 _id 列作为向下兼容（存储首个ID）
-- 创建时间: 2026-03-29
-- =====================================================

-- ===================== pm_requirement =====================
ALTER TABLE pm_requirement ADD COLUMN assignee_ids VARCHAR(500) DEFAULT NULL COMMENT '负责人ID列表(JSON数组)';
ALTER TABLE pm_requirement ADD COLUMN developer_ids VARCHAR(500) DEFAULT NULL COMMENT '开发人员ID列表(JSON数组)';
ALTER TABLE pm_requirement ADD COLUMN tester_ids VARCHAR(500) DEFAULT NULL COMMENT '测试人员ID列表(JSON数组)';
ALTER TABLE pm_requirement ADD COLUMN accepter_ids VARCHAR(500) DEFAULT NULL COMMENT '验收人ID列表(JSON数组)';

-- 存量数据迁移
UPDATE pm_requirement SET assignee_ids = CONCAT('[', assignee_id, ']') WHERE assignee_id IS NOT NULL AND assignee_ids IS NULL;
UPDATE pm_requirement SET developer_ids = CONCAT('[', developer_id, ']') WHERE developer_id IS NOT NULL AND developer_ids IS NULL;
UPDATE pm_requirement SET tester_ids = CONCAT('[', tester_id, ']') WHERE tester_id IS NOT NULL AND tester_ids IS NULL;
UPDATE pm_requirement SET accepter_ids = CONCAT('[', accepter_id, ']') WHERE accepter_id IS NOT NULL AND accepter_ids IS NULL;

-- ===================== pm_sub_requirement =====================
ALTER TABLE pm_sub_requirement ADD COLUMN assignee_ids VARCHAR(500) DEFAULT NULL COMMENT '负责人ID列表(JSON数组)';
ALTER TABLE pm_sub_requirement ADD COLUMN developer_ids VARCHAR(500) DEFAULT NULL COMMENT '开发人员ID列表(JSON数组)';
ALTER TABLE pm_sub_requirement ADD COLUMN tester_ids VARCHAR(500) DEFAULT NULL COMMENT '测试人员ID列表(JSON数组)';
ALTER TABLE pm_sub_requirement ADD COLUMN accepter_ids VARCHAR(500) DEFAULT NULL COMMENT '验收人ID列表(JSON数组)';

-- 存量数据迁移
UPDATE pm_sub_requirement SET assignee_ids = CONCAT('[', assignee_id, ']') WHERE assignee_id IS NOT NULL AND assignee_ids IS NULL;
UPDATE pm_sub_requirement SET developer_ids = CONCAT('[', developer_id, ']') WHERE developer_id IS NOT NULL AND developer_ids IS NULL;
UPDATE pm_sub_requirement SET tester_ids = CONCAT('[', tester_id, ']') WHERE tester_id IS NOT NULL AND tester_ids IS NULL;
UPDATE pm_sub_requirement SET accepter_ids = CONCAT('[', accepter_id, ']') WHERE accepter_id IS NOT NULL AND accepter_ids IS NULL;

-- ===================== pm_task =====================
ALTER TABLE pm_task ADD COLUMN assignee_ids VARCHAR(500) DEFAULT NULL COMMENT '负责人ID列表(JSON数组)';
ALTER TABLE pm_task ADD COLUMN developer_ids VARCHAR(500) DEFAULT NULL COMMENT '开发人员ID列表(JSON数组)';
ALTER TABLE pm_task ADD COLUMN tester_ids VARCHAR(500) DEFAULT NULL COMMENT '测试人员ID列表(JSON数组)';

-- 存量数据迁移
UPDATE pm_task SET assignee_ids = CONCAT('[', assignee_id, ']') WHERE assignee_id IS NOT NULL AND assignee_ids IS NULL;
UPDATE pm_task SET developer_ids = CONCAT('[', developer_id, ']') WHERE developer_id IS NOT NULL AND developer_ids IS NULL;
UPDATE pm_task SET tester_ids = CONCAT('[', tester_id, ']') WHERE tester_id IS NOT NULL AND tester_ids IS NULL;

-- ===================== pm_defect =====================
ALTER TABLE pm_defect ADD COLUMN assignee_ids VARCHAR(500) DEFAULT NULL COMMENT '处理人ID列表(JSON数组)';
ALTER TABLE pm_defect ADD COLUMN reporter_ids VARCHAR(500) DEFAULT NULL COMMENT '报告人ID列表(JSON数组)';

-- 存量数据迁移
UPDATE pm_defect SET assignee_ids = CONCAT('[', assignee_id, ']') WHERE assignee_id IS NOT NULL AND assignee_ids IS NULL;
UPDATE pm_defect SET reporter_ids = CONCAT('[', reporter_id, ']') WHERE reporter_id IS NOT NULL AND reporter_ids IS NULL;

-- ===================== pm_project =====================
ALTER TABLE pm_project ADD COLUMN owner_ids VARCHAR(500) DEFAULT NULL COMMENT '负责人ID列表(JSON数组)';

-- 存量数据迁移
UPDATE pm_project SET owner_ids = CONCAT('[', owner_id, ']') WHERE owner_id IS NOT NULL AND owner_ids IS NULL;

-- ===================== pm_release_plan =====================
ALTER TABLE pm_release_plan ADD COLUMN owner_ids VARCHAR(500) DEFAULT NULL COMMENT '负责人ID列表(JSON数组)';

-- 存量数据迁移
UPDATE pm_release_plan SET owner_ids = CONCAT('[', owner_id, ']') WHERE owner_id IS NOT NULL AND owner_ids IS NULL;

-- ===================== test_plan =====================
ALTER TABLE test_plan ADD COLUMN owner_ids VARCHAR(500) DEFAULT NULL COMMENT '负责人ID列表(JSON数组)';

-- 存量数据迁移
UPDATE test_plan SET owner_ids = CONCAT('[', owner_id, ']') WHERE owner_id IS NOT NULL AND owner_ids IS NULL;
