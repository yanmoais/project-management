-- 批量修改可能存储富文本/附件/Base64图片的 TEXT 列为 LONGTEXT
-- 原因：用户在富文本编辑器中粘贴图片会产生 Base64 数据，超过 TEXT 类型 65535 字节限制
-- 日期：2026-03-31

-- ========== 需求模块 ==========
-- 需求描述（富文本编辑器，可粘贴图片）
ALTER TABLE pm_requirement MODIFY COLUMN description LONGTEXT;
-- 需求附件（JSON 数组，可能包含多个附件信息）
ALTER TABLE pm_requirement MODIFY COLUMN attachments LONGTEXT;

-- ========== 子需求模块 ==========
-- 子需求附件
ALTER TABLE pm_sub_requirement MODIFY COLUMN attachments LONGTEXT;

-- ========== 缺陷模块 ==========
-- 缺陷附件
ALTER TABLE pm_defect MODIFY COLUMN attachments LONGTEXT;

-- ========== 项目模块 ==========
-- 项目描述（富文本）
ALTER TABLE pm_project MODIFY COLUMN description LONGTEXT;

-- ========== 发版模块 ==========
-- 发版描述（富文本）
ALTER TABLE pm_release MODIFY COLUMN description LONGTEXT;
-- 发版说明（富文本）
ALTER TABLE pm_release_plan MODIFY COLUMN release_note LONGTEXT;
-- 风险评估（富文本）
ALTER TABLE pm_release_plan MODIFY COLUMN risk_assessment LONGTEXT;
-- 回滚计划（富文本）
ALTER TABLE pm_release_plan MODIFY COLUMN rollback_plan LONGTEXT;

-- ========== 测试用例 ==========
-- 测试步骤（JSON/富文本，可能包含截图）
ALTER TABLE test_case MODIFY COLUMN steps LONGTEXT;
-- 预期结果（可能包含截图）
ALTER TABLE test_case MODIFY COLUMN expected_result LONGTEXT;
-- 前置条件
ALTER TABLE test_case MODIFY COLUMN pre_condition LONGTEXT;

-- ========== 通知/公告 ==========
-- 系统公告内容（富文本）
ALTER TABLE sys_notice MODIFY COLUMN notice_content LONGTEXT;
-- 站内信内容（HTML 模板）
ALTER TABLE sys_notification MODIFY COLUMN content LONGTEXT;
