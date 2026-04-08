-- ============================================================
-- 业务数据初始化清理脚本
-- 用途：清除需求、测试、发版、缺陷、工作流实例等业务数据
-- 保留：项目空间、项目列表、工作流定义（模板）、系统配置
-- 使用前请确认已备份数据库！
-- ============================================================

-- 临时关闭外键检查，避免清除顺序导致的约束报错
SET FOREIGN_KEY_CHECKS = 0;

-- ============================================================
-- 第一步：清除工作流运行时实例数据（不影响工作流定义本身）
-- ============================================================

-- 实体分支执行状态
TRUNCATE TABLE wf_branch_execution_state;

-- 实体当前工作流状态
TRUNCATE TABLE wf_entity_workflow_state;

-- 工作流流转操作日志
TRUNCATE TABLE wf_workflow_transition_log;

-- 实体动态角色分配记录
TRUNCATE TABLE wf_entity_role_assignment;

-- ============================================================
-- 第二步：清除测试管理数据
-- ============================================================

-- 测试用例执行日志
TRUNCATE TABLE test_case_log;

-- 测试用例
TRUNCATE TABLE test_case;

-- 测试计划
TRUNCATE TABLE test_plan;

-- ============================================================
-- 第三步：清除发版计划数据
-- ============================================================

-- 发版回滚记录
TRUNCATE TABLE pm_release_rollback;

-- 发版状态变更日志
TRUNCATE TABLE pm_release_status_log;

-- 发版计划与需求关联
TRUNCATE TABLE pm_release_requirement;

-- 发版计划
TRUNCATE TABLE pm_release_plan;

-- ============================================================
-- 第四步：清除需求管理数据（依赖关系：子需求 → 父需求）
-- ============================================================

-- 子需求关注记录
TRUNCATE TABLE pm_sub_requirement_follow;

-- 需求关注记录
TRUNCATE TABLE pm_requirement_follow;

-- 项目任务
TRUNCATE TABLE pm_task;

-- 缺陷
TRUNCATE TABLE pm_defect;

-- 子需求
TRUNCATE TABLE pm_sub_requirement;

-- 父需求
TRUNCATE TABLE pm_requirement;

-- 成员变更日志（可选，根据需要决定是否清除）
-- TRUNCATE TABLE pm_member_change_log;

-- ============================================================
-- 恢复外键检查
-- ============================================================

SET FOREIGN_KEY_CHECKS = 1;

-- ============================================================
-- 验证：清除后各表应均为 0 条记录
-- ============================================================

SELECT '=== 清除结果验证 ===' AS 说明;

SELECT 'wf_branch_execution_state'   AS 表名, COUNT(*) AS 剩余记录数 FROM wf_branch_execution_state
UNION ALL
SELECT 'wf_entity_workflow_state',   COUNT(*) FROM wf_entity_workflow_state
UNION ALL
SELECT 'wf_workflow_transition_log', COUNT(*) FROM wf_workflow_transition_log
UNION ALL
SELECT 'wf_entity_role_assignment',  COUNT(*) FROM wf_entity_role_assignment
UNION ALL
SELECT 'test_case_log',              COUNT(*) FROM test_case_log
UNION ALL
SELECT 'test_case',                  COUNT(*) FROM test_case
UNION ALL
SELECT 'test_plan',                  COUNT(*) FROM test_plan
UNION ALL
SELECT 'pm_release_rollback',        COUNT(*) FROM pm_release_rollback
UNION ALL
SELECT 'pm_release_status_log',      COUNT(*) FROM pm_release_status_log
UNION ALL
SELECT 'pm_release_requirement',     COUNT(*) FROM pm_release_requirement
UNION ALL
SELECT 'pm_release_plan',            COUNT(*) FROM pm_release_plan
UNION ALL
SELECT 'pm_sub_requirement_follow',  COUNT(*) FROM pm_sub_requirement_follow
UNION ALL
SELECT 'pm_requirement_follow',      COUNT(*) FROM pm_requirement_follow
UNION ALL
SELECT 'pm_task',                    COUNT(*) FROM pm_task
UNION ALL
SELECT 'pm_defect',                  COUNT(*) FROM pm_defect
UNION ALL
SELECT 'pm_sub_requirement',         COUNT(*) FROM pm_sub_requirement
UNION ALL
SELECT 'pm_requirement',             COUNT(*) FROM pm_requirement;

SELECT '=== 保留数据验证 ===' AS 说明;

SELECT 'project_space'           AS 表名, COUNT(*) AS 保留记录数 FROM project_space
UNION ALL
SELECT 'pm_project',             COUNT(*) FROM pm_project
UNION ALL
SELECT 'wf_workflow_definition', COUNT(*) FROM wf_workflow_definition
UNION ALL
SELECT 'wf_workflow_node',       COUNT(*) FROM wf_workflow_node
UNION ALL
SELECT 'wf_workflow_edge',       COUNT(*) FROM wf_workflow_edge;
